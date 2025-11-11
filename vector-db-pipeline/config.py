from azure.keyvault.secrets import SecretClient  
from langchain_openai import AzureChatOpenAI, AzureOpenAIEmbeddings  
from azure.identity import (  
    DefaultAzureCredential,  
    DeviceCodeCredential,  
    InteractiveBrowserCredential,  
    ManagedIdentityCredential  
)  
  
class ConfigManager:  
    """  
    A configuration manager class to handle credential retrieval and secret fetching  
    from Azure Key Vault following OOP principles.  
    """  
    def __init__(self, logger, key_vault_name: str = "kv-coilai-devqa-ywfh"):  
        self.logger = logger  
        self.key_vault_name = key_vault_name  
        self.kv_uri = f"https://{self.key_vault_name}.vault.azure.net"  
        self.credential = self._get_credential()  
        self.kv_client = SecretClient(vault_url=self.kv_uri, credential=self.credential)  
        self.logger.info(f"ConfigManager initialized for vault: {self.kv_uri}")  
  
    def _get_credential(self):  
        """  
        Obtain Azure credentials by trying multiple credential options in sequence.  
        """  
        try:  
            credential = ManagedIdentityCredential()  
            credential.get_token("https://management.azure.com/.default")  
            self.logger.info("Using ManagedIdentityCredential for Azure authentication.")  
            return credential  
        except Exception as ex:  
            self.logger.warning(f"ManagedIdentityCredential failed: {ex}")  
  
        try:  
            credential = DefaultAzureCredential()  
            credential.get_token("https://management.azure.com/.default")  
            self.logger.info("Using DefaultAzureCredential for Azure authentication.")  
            return credential  
        except Exception as ex:  
            self.logger.warning(f"DefaultAzureCredential failed: {ex}")  
  
        try:  
            credential = DeviceCodeCredential(additionally_allowed_tenants=['*'])  
            credential.get_token("https://management.azure.com/.default")  
            self.logger.info("Using DeviceCodeCredential for Azure authentication.")  
            return credential  
        except Exception as ex2:  
            self.logger.warning(f"DeviceCodeCredential failed: {ex2}")  
  
        try:  
            credential = InteractiveBrowserCredential()  
            credential.get_token("https://management.azure.com/.default")  
            self.logger.info("Using InteractiveBrowserCredential for Azure authentication.")  
            return credential  
        except Exception as ex3:  
            self.logger.error(f"All credential options failed: {ex3}")  
            raise  
  
    def _get_secrets(self, secret_names: list) -> dict:  
        """  
        Helper method to retrieve multiple secrets from Azure Key Vault.  
        Returns a dictionary with secret names as keys and their values or None as values.  
        """  
        secret_values = {}  
        for secret_name in secret_names:  
            try:  
                value = self.kv_client.get_secret(secret_name).value  
                secret_values[secret_name] = value  
                self.logger.info(f"Retrieved secret: {secret_name}")  
            except Exception as ex:  
                self.logger.error(f"Error retrieving secret '{secret_name}': {ex}")  
                secret_values[secret_name] = None  
        return secret_values  
  
    def get_blob_secrets(self):  
        """  
        Retrieve blob connection string from Key Vault.  
        Returns connection string  
        """  
        secrets_to_get = ["AZURE-BLOB-CONNECTION-STRING"]  
        secret_values = self._get_secrets(secrets_to_get)  
        return secret_values["AZURE-BLOB-CONNECTION-STRING"]  
    

    def get_applicationinsights_secrets(self):  
        """  
        Retrieve applicationinsights connection string from Key Vault.  
        Returns connection string  
        """  
        secrets_to_get = ["APPLICATIONINSIGHTS-CONNECTION-STRING"]  
        secret_values = self._get_secrets(secrets_to_get)  
        return secret_values["APPLICATIONINSIGHTS-CONNECTION-STRING"] 
  
    def get_openai_llm_secrets(self):  
        """  
        Retrieve OpenAI configuration from Key Vault.  
        Returns a tuple: (openai_endpoint, openai_key)  
        """  
        secrets_to_get = ["GPT41-KEY", "AOAI-ENDPOINT", "GPT41-DEPLOYMENT-NAME"]  
        secret_values = self._get_secrets(secrets_to_get)  
        return secret_values["GPT41-KEY"], secret_values["AOAI-ENDPOINT"], secret_values["GPT41-DEPLOYMENT-NAME"]  
  
    def get_openai_embedding_secrets(self):  
        """  
        Retrieve OpenAI configuration from Key Vault.  
        Returns a tuple: (openai_endpoint, openai_key)  
        """  
        secrets_to_get = ["AOAI-EMBEDDING-KEY", "AOAI-ENDPOINT", "EMBEDDING-LARGE-DEPLOYMENT-NAME"]  
        secret_values = self._get_secrets(secrets_to_get)  
        return secret_values["AOAI-EMBEDDING-KEY"], secret_values["AOAI-ENDPOINT"], secret_values["EMBEDDING-LARGE-DEPLOYMENT-NAME"]  
  
    def get_llm(self):  
        """  
        Create and return an AzureChatOpenAI LLM instance using the provided API key and endpoint.  
        """  
        api_key, endpoint, deployment = self.get_openai_llm_secrets()  
        self.logger.info("Creating AzureChatOpenAI LLM instance.")  
        return AzureChatOpenAI(  
            azure_deployment=deployment,  
            model="gpt-4.1",  
            api_version="2025-01-01-preview",  
            api_key=api_key,  
            azure_endpoint=endpoint,  
            temperature=0.1,  
            max_tokens=5000,  
            max_retries=2,  
            default_headers={"Ocp-Apim-Subscription-Key": api_key}  
        )  
  
    def get_embeddings(self) -> AzureOpenAIEmbeddings:  
        """  
        Create and return AzureOpenAIEmbeddings using the provided API key and endpoint.  
        """  
        api_key, endpoint, deployment = self.get_openai_embedding_secrets()  
        self.logger.info("Creating AzureOpenAIEmbeddings instance.")  
        return AzureOpenAIEmbeddings(  
            azure_deployment=deployment,  
            azure_endpoint=endpoint,  
            api_key=api_key,  
            chunk_size=4000,  
            default_headers={"Ocp-Apim-Subscription-Key": api_key}  
        )  
  
    def get_doc_intel_secrets(self):  
        """  
        Retrieve Document Intelligence secret from Key Vault.  
        Returns a tuple: (DocumentIntelligence-Endpoint, DocumentIntelligence-Key)  
        """  
        secrets_to_get = ["DocumentIntelligence-Endpoint", "DocumentIntelligence-Key"]  
        secret_values = self._get_secrets(secrets_to_get)  
        return secret_values["DocumentIntelligence-Endpoint"], secret_values["DocumentIntelligence-Key"]

    def get_azure_search_secrets(self):
        """
        Retrieve Azure Search configuration from Key Vault.
        Returns a tuple: (azure_search_endpoint, azure_search_key)
        """
        secrets_to_get = ["AZURE_SEARCH_API_KEY"]
        secret_values = self._get_secrets(secrets_to_get)
        return "https://multimodal-ai-search.search.windows.net", secret_values["AZURE_SEARCH_API_KEY"]

    def get_product_specs_index_name(self):
        """
        Return the product specs index name.
        """
        return "multimodal-ai-search"

    def get_metadata_index_name(self):
        """
        Return the metadata index name.
        """
        return "metadata-db"
