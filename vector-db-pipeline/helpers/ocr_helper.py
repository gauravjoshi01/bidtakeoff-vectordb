import os  
from azure.identity import ManagedIdentityCredential  
from azure.keyvault.secrets import SecretClient  
from azure.core.credentials import AzureKeyCredential  
from azure.ai.documentintelligence import DocumentIntelligenceClient  
from azure.ai.documentintelligence.models import AnalyzeResult  
import pickle
import tempfile 
  
  
class DocumentOCRProcessor:  
    """  
    A class to process a document file by extracting OCR text using Document Intelligence.  
    """  
  
    def __init__(self, archive_directory, logger, config_manager, blob_manager) -> None:  
        """  
        Initialize the DocumentOCRProcessor by configuring logging, ensuring  
        the archive directory exists, and setting up the Document Intelligence client.  
          
        :param vault_url: The URL of the Azure Key Vault.  
        :param archive_directory: The directory where document intelligence results will be stored.  
        """  
        self.archive_directory = archive_directory

        self.container = "bid-takeoff"
         
        self.endpoint, self.key = config_manager.get_doc_intel_secrets()

        self.document_intelligence_client = DocumentIntelligenceClient(endpoint=self.endpoint, credential=AzureKeyCredential(self.key))
      

  
    def analyze_document(self, file_path: str) -> AnalyzeResult:  
        """  
        Analyze the document using the Document Intelligence client.  
          
        :param file_path: The path to the file to analyze.  
        :return: The analysis result.  
        """  
        # analyze the document using doc intelleigence client
        with open(file_path, "rb") as f:
            poller = self.document_intelligence_client.begin_analyze_document("prebuilt-layout", body=f,output_content_format="markdown")
        result: AnalyzeResult = poller.result()
        
        return result  

    def save_ocr_result(self, result, blob_path: str) -> None:  
        """  
        Save the OCR result as a pickle file to a temporary directory,  
        then upload it to blob storage.  
        :param result: The AnalyzeResult object containing OCR content.  
        :param blob_path: The path (blob name) where the OCR result should be saved in blob storage.  
        """  
        file_name = os.path.basename(blob_path)
        try:  
            with tempfile.TemporaryDirectory() as tmpdirname:  
                local_path = os.path.join(tmpdirname, file_name)  
                self.logger.info(f"Saving OCR result to temporary file {local_path}...")  
                with open(local_path, "wb") as pickle_file:  
                    pickle.dump(result, pickle_file)  
                self.logger.info(f"OCR result successfully saved to temporary file {local_path}. Uploading to blob: {blob_path}")  
                # Upload to blob storage (assuming container_name is set somewhere)  
                self.blob_manager.upload_blob(self.container, blob_path, local_path) 
                self.logger.info(f"OCR result successfully uploaded to blob storage at {blob_path}.")  
        except Exception as e:  
            self.logger.error(f"Failed to save and upload OCR result to {blob_path}. Error: {e}", exc_info=True)  
            raise  
  
  
    def process_file(self, blob_path: str) -> str:  
        """  
        Process the input PDF file by checking for an existing OCR file,  
        generating OCR if needed, and saving the result.  
          
        :param file_path: The path to the PDF file.  
        :return: The OCR text content.  
        """  
        base_filename = os.path.splitext(os.path.basename(blob_path))[0]  
        ocr_blob_path = os.path.join(self.archive_directory, f"{base_filename}.pkl") 

  
        # If the OCR file already exists, read and return its content.  
        if blob_manager.blob_exists(self.container, ocr_blob_path):  
            logging.info("OCR file already exists: %s", ocr_blob_path)

            # download the file
            with tempfile.TemporaryDirectory() as tmpdirname:  
                local_path = os.path.join(tmpdirname, os.path.basename(ocr_blob_path))

                blob_manager.download_blob(self.container, ocr_blob_path, local_path)

                with open(local_path, "rb") as pickle_file:  
                    return pickle.load(pickle_file)  
  
        # Otherwise, analyze the document and save the OCR result.  
        logging.info("Processing file: %s", file_path)  
        # download the file
        with tempfile.TemporaryDirectory() as tmpdirname:  
            file_path = os.path.join(tmpdirname, os.path.basename(blob_path))
            blob_manager.download_blob(self.container, ocr_blob_path, local_path)
            result = self.analyze_document(file_path)  
            self.save_ocr_result(result, ocr_blob_path)  
            return result  
  
if __name__ == "__main__": 
    import urllib.parse  
    blob_path = "https://stcoilaidevqaeastus2ywfh.blob.core.windows.net/bid-takeoff/internal_docs/Chillers/Air%20Cooled%20Screw/201.31-EG1.pdf"
    blob_path = urllib.parse.unquote(blob_path)
    blob_directory = os.path.dirname(blob_path.replace("https://stcoilaidevqaeastus2ywfh.blob.core.windows.net/bid-takeoff/",""))

    # Doc Intelligence archive directory
    archive_directory = os.path.join("raw_ocr_data",blob_directory)
     
    base_filename = os.path.splitext(os.path.basename(blob_path))[0]  
    ocr_blob_path = os.path.join(archive_directory, f"{base_filename}.pkl") 

    print(ocr_blob_path)

    # # If the OCR file already exists, read and return its content.  
    # if blob_manager.blob_exists(self.container, ocr_blob_path): 
    #     print("file exists") 