#this code is write to combine the sheets available into a single sheet 

import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from pathlib import Path
import warnings
import time
warnings.filterwarnings('ignore')

def setup_google_sheets_connection(credentials_path):
    """
    Set up connection to Google Sheets using service account credentials
    
    Args:
        credentials_path (str): Path to your Google service account JSON file
    
    Returns:
        gspread.Client: Authenticated Google Sheets client
    """
    # Define the scope for Google Sheets and Drive API
    scope = [
        'https://spreadsheets.google.com/feeds',
        'https://www.googleapis.com/auth/drive'
    ]
    
    # Authenticate using service account credentials
    credentials = Credentials.from_service_account_file(
        credentials_path, scopes=scope
    )
    
    # Create and return the client
    client = gspread.authorize(credentials)
    return client

def create_sheet_name(filename):
    """
    Create a valid Google Sheets sheet name from filename
    
    Args:
        filename (str): Original filename
    
    Returns:
        str: Valid sheet name (max 100 chars, no special characters)
    """
    # Remove file extension and clean the name
    sheet_name = Path(filename).stem
    
    # Replace invalid characters with underscores
    invalid_chars = ['[', ']', '*', '?', ':', '\\', '/', "'"]
    for char in invalid_chars:
        sheet_name = sheet_name.replace(char, '_')
    
    # Limit to 100 characters (Google Sheets limit)
    if len(sheet_name) > 100:
        sheet_name = sheet_name[:100]
    
    return sheet_name

def combine_csv_to_google_sheets(folder_path, credentials_path, workbook_name):
    """
    Combine all CSV files from a folder into a single Google Sheets workbook
    with each CSV as a separate sheet
    
    Args:
        folder_path (str): Path to the "Final" folder containing CSV files
        credentials_path (str): Path to Google service account credentials
        workbook_name (str): Name for the new Google Sheets workbook
    
    Returns:
        str: URL of the created Google Sheets workbook
    """
    # Set up Google Sheets connection
    print("🔐 Setting up Google Sheets connection...")
    client = setup_google_sheets_connection(credentials_path)
    
    # Create new Google Sheets workbook
    print(f"📊 Creating new workbook: {workbook_name}")
    workbook = client.create(workbook_name)
    
    # Get list of CSV files in the folder
    folder_path = Path(folder_path)
    if not folder_path.exists():
        raise FileNotFoundError(f"Folder '{folder_path}' does not exist")
    
    # Get all CSV files
    csv_files = [f for f in folder_path.iterdir() 
                 if f.is_file() and f.suffix.lower() == '.csv']
    
    if not csv_files:
        print("❌ No CSV files found in the folder")
        return None
    
    print(f"📁 Found {len(csv_files)} CSV files to process")
    
    # Process each CSV file
    sheet_count = 0
    successful_sheets = []
    failed_files = []
    
    for file_path in csv_files:
        print(f"📄 Processing: {file_path.name}")
        
        try:
            # Try different encodings for CSV files
            encodings = ['utf-8', 'latin-1', 'cp1252', 'iso-8859-1']
            df = None
            
            for encoding in encodings:
                try:
                    df = pd.read_csv(file_path, encoding=encoding)
                    break
                except UnicodeDecodeError:
                    continue
            
            if df is None:
                print(f"⚠️  Could not read {file_path.name} with any encoding")
                failed_files.append(f"{file_path.name}: Encoding Error")
                continue
            
            # Handle empty files
            if df.empty:
                print(f"⚠️  Skipping {file_path.name} - file is empty")
                failed_files.append(f"{file_path.name}: Empty file")
                continue
            
            # Create sheet name
            sheet_name = create_sheet_name(file_path.name)
            
            # Ensure unique sheet names
            original_sheet_name = sheet_name
            counter = 1
            while sheet_name in successful_sheets:
                sheet_name = f"{original_sheet_name}_{counter}"[:100]
                counter += 1
            
            try:
                # Create new sheet (or use existing default sheet for first file)
                if sheet_count == 0:
                    # Rename the default sheet
                    sheet = workbook.sheet1
                    sheet.update_title(sheet_name)
                else:
                    # Add new sheet
                    sheet = workbook.add_worksheet(
                        title=sheet_name, 
                        rows=min(len(df) + 1, 1000),  # Limit rows for performance
                        cols=min(len(df.columns), 26)  # Limit columns
                    )
                
                # Handle large datasets by truncating
                if len(df) > 1000:
                    print(f"⚠️  Large file detected ({len(df)} rows). Truncating to 1000 rows.")
                    df = df.head(1000)
                
                # Prepare data for upload (including headers)
                data = [df.columns.tolist()] + df.fillna('').values.tolist()
                
                # Upload data to sheet
                sheet.update('A1', data)
                
                successful_sheets.append(sheet_name)
                print(f"✅ Successfully added '{sheet_name}' with {len(df)} rows × {len(df.columns)} columns")
                sheet_count += 1
                
                # Rate limiting to avoid API quota issues
                time.sleep(1)
                
            except Exception as e:
                print(f"❌ Error creating sheet for {file_path.name}: {str(e)}")
                failed_files.append(f"{file_path.name}: Sheet creation error")
                continue
                
        except Exception as e:
            print(f"❌ Error processing {file_path.name}: {str(e)}")
            failed_files.append(f"{file_path.name}: {str(e)}")
            continue
    
    # Share the workbook (make it accessible)
    try:
        workbook.share('', perm_type='anyone', role='reader')
        print(f"🔗 Workbook shared publicly")
    except Exception as e:
        print(f"⚠️  Could not share workbook publicly: {e}")
    
    # Summary report
    print(f"\n📊 Processing Summary:")
    print(f"✅ Successful sheets: {len(successful_sheets)}")
    print(f"❌ Failed files: {len(failed_files)}")
    
    if failed_files:
        print("\n❌ Failed files:")
        for failure in failed_files:
            print(f"   - {failure}")
    
    print(f"\n🎉 Successfully created Google Sheets workbook with {sheet_count} sheets!")
    print(f"🔗 Workbook URL: {workbook.url}")
    
    return workbook.url

# Main execution function
def main():
    """
    Main execution function with configuration
    """
    # Configuration - UPDATE THESE PATHS
    FOLDER_PATH = "Final"  # Your folder path containing CSV files
    CREDENTIALS_PATH = "vernal-dispatch-464607-r2-970f4a2f04c0.json"  # Update this path
    WORKBOOK_NAME = "MAHE_Faculty_Detail_Files"  # Name for your Google Sheets workbook
    
    try:
        # Combine CSV files to Google Sheets
        workbook_url = combine_csv_to_google_sheets(
            folder_path=FOLDER_PATH,
            credentials_path=CREDENTIALS_PATH,
            workbook_name=WORKBOOK_NAME
        )
        
        if workbook_url:
            print(f"\n📋 Your combined Google Sheets workbook is ready!")
            print(f"🔗 Access it here: {workbook_url}")
        
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        print("\n🔧 Troubleshooting tips:")
        print("1. Ensure Google Sheets API is enabled in Google Cloud Console")
        print("2. Check your service account credentials file path")
        print("3. Verify the 'Final' folder exists and contains CSV files")
        print("4. Install required packages: pip install pandas gspread google-auth")

if __name__ == "__main__":
    main()
