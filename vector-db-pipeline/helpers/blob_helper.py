from azure.storage.blob import BlobServiceClient   
  
class AzureBlobManager:  
    """  
    A manager class for Azure Blob Storage operations such as uploading, downloading,  
    and checking the existence of blobs.  
    """  
  
    def __init__(self, logger, config_manager):  
        """  
        Initializes the AzureBlobManager by retrieving the connection string  
        from the configuration manager and creating a BlobServiceClient.  
  
        Args:  
            logger (logging.Logger): Logger instance to use for logging.  
        """  
        self.logger = logger  
        self.connection_string = config_manager.get_blob_secrets()  # Get connection string from config  
        self.blob_service_client = BlobServiceClient.from_connection_string(self.connection_string)  
        self.logger.info("AzureBlobManager initialized.")  
  
    def download_blob(self, container_name, blob_name, download_file_path):  
        """  
        Downloads a blob from the specified container to a local file.  
  
        Args:  
            container_name (str): Name of the Azure Blob container.  
            blob_name (str): Name of the blob to download.  
            download_file_path (str): Local file path to save the downloaded blob.  
        """  
        try:  
            container_client = self.blob_service_client.get_container_client(container_name)  
            blob_client = container_client.get_blob_client(blob_name)  
            with open(download_file_path, "wb") as download_file:  
                download_file.write(blob_client.download_blob().readall())  
            self.logger.info(f"Downloaded blob '{blob_name}' to '{download_file_path}' in container '{container_name}'.")  
        except Exception as e:  
            self.logger.error(f"Failed to download blob '{blob_name}' from container '{container_name}': {e}", exc_info=True)  
            raise  
  
    def upload_blob(self, container_name, blob_name, upload_file_path):  
        """  
        Uploads a local file to a specified blob in the container.  
  
        Args:  
            container_name (str): Name of the Azure Blob container.  
            blob_name (str): Name of the blob to create or overwrite.  
            upload_file_path (str): Local file path of the file to upload.  
        """  
        try:  
            container_client = self.blob_service_client.get_container_client(container_name)  
            blob_client = container_client.get_blob_client(blob_name)  
            with open(upload_file_path, "rb") as data:  
                blob_client.upload_blob(data, overwrite=True)  
            self.logger.info(f"Uploaded '{upload_file_path}' to blob '{blob_name}' in container '{container_name}'.")  
        except Exception as e:  
            self.logger.error(f"Failed to upload file '{upload_file_path}' to blob '{blob_name}' in container '{container_name}': {e}", exc_info=True)  
            raise  
  
    def blob_exists(self, container_name, blob_name):  
        """  
        Checks if a blob exists in the specified container.  
  
        Args:  
            container_name (str): Name of the Azure Blob container.  
            blob_name (str): Name of the blob to check.  
  
        Returns:  
            bool: True if the blob exists, False otherwise.  
        """  
        try:  
            container_client = self.blob_service_client.get_container_client(container_name)  
            blob_client = container_client.get_blob_client(blob_name)  
            exists = blob_client.exists()  
            self.logger.info(f"Blob '{blob_name}' exists in container '{container_name}': {exists}")  
            return exists  
        except Exception as e:  
            self.logger.error(f"Failed to check existence of blob '{blob_name}' in container '{container_name}': {e}", exc_info=True)  
            raise  
  

if __name__ == "__main__":
    import logging  
    logger = logging.getLogger("logger")  
    logger.setLevel(logging.INFO)  

    from config import ConfigManager 
    config_manager = ConfigManager(logger)
    # print(config_manager.get_blob_secrets())
    blob_manager = AzureBlobManager(logger, config_manager)
    print(blob_manager.connection_string)
 