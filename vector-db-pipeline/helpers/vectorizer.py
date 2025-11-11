import os  
import uuid  
import logging  
import tempfile
import math
from typing import List, Dict
from collections import defaultdict   
from langchain_community.vectorstores import FAISS  
from langchain_openai import AzureOpenAIEmbeddings  
from langchain_core.documents import Document  
  
  
class VectorStoreBuilder:  
    """  
    A class to build, update, and save a FAISS vector store from document chunks.  
    """  
  
    def __init__(self, logger, config_manager, blob_manager):
        """  
        Initialize the VectorStoreBuilder.  
  
        :param vector_store_directory: The directory where the vector store will be saved.  
        """  
        self.config_manager = config_manager 
        self.embeddings = self.config_manager.get_embeddings()  
        self.vector_store_directory = "vector-db" 
        self.blob_manager = blob_manager
  
        # Configure logging  
        logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")  
  
    def create_documents(self, chunks: List[Dict], document_metadata: Dict) -> List[Document]:  
        """  
        Convert provided chunks into LangChain Document objects, adding a unique UUID to metadata. 
        Merge metadata from chunks with additional metadata provided. 
  
        :param chunks: A list of dictionaries representing the chunks.  
        :param document_metadata: dictionary of additional document related metadata.
        :return: A list of Document objects.  
        """  
        documents = []  
        for chunk in chunks:  
            content = chunk.get("Content")  
            if not content:  
                logging.warning("Chunk is missing 'Content': %s", chunk)  
                continue  
  
            # Exclude 'Content' from metadata and add a unique ID  
            metadata = {k: v for k, v in chunk.items() if k != "Content"}  
            metadata["id"] = str(uuid.uuid4())  

            # Merge with document metadata (document_metadata takes priority if keys clash)  
            combined_metadata = {**metadata, **document_metadata}  
  
            documents.append(Document(page_content=content, metadata=combined_metadata))  
        return documents  
  
    def build_vectorstore(self, documents: List[Document]) -> FAISS:  
        """  
        Build a FAISS vector store from the provided documents.  
  
        :param documents: A list of Document objects.  
        :return: A FAISS vector store.  
        """  
        return FAISS.from_documents(documents, self.embeddings)  
  
    def save_vectorstore_local(self, vectorstore: FAISS, store_name: str) -> None:  
        """  
        Save the FAISS vector store to a local directory.  
  
        :param vectorstore: The FAISS vector store instance.  
        :param store_name: The name of the vector store (used for the subdirectory name).  
        """  
        os.makedirs(self.vector_store_directory, exist_ok=True)  
        vector_store_path = os.path.join(self.vector_store_directory, store_name)  
        vectorstore.save_local(vector_store_path)  
        logging.info("FAISS vector store created and saved at: %s", vector_store_path)  
  
    def save_vectorstore_blob(self, vectorstore: FAISS, store_name: str) -> None:  
        """  
        Save the FAISS vector store to Azure Blob Storage.  
    
        :param vectorstore: The FAISS vector store instance.  
        :param store_name: The name of the vector store (used for the blob prefix).  
        """  
        # Save to a temporary local directory  
        with tempfile.TemporaryDirectory() as tmpdirname:  
            vectorstore.save_local(tmpdirname)  
            logging.info("FAISS vector store saved locally at: %s", tmpdirname) 

            container_name = self.vector_store_directory
    
            # Upload all files in tmpdirname to blob storage under the store_name prefix  
            for filename in os.listdir(tmpdirname):  
                local_path = os.path.join(tmpdirname, filename)  
                blob_path = f"{store_name}/{filename}"

                self.blob_manager.upload_blob(container_name, blob_path, local_path)  
    
        logging.info("FAISS vector store uploaded to blob storage under prefix: %s", store_name)  
  
    def load_vectorstore_local(self, store_name: str) -> FAISS:  
        """  
        Load an existing FAISS vector store from a local directory.  
        """  
        vector_store_path = os.path.join(self.vector_store_directory, store_name)  
        if not os.path.exists(vector_store_path):  
            logging.error("Vector store not found at: %s", vector_store_path)  
            raise FileNotFoundError(f"Vector store not found at: {vector_store_path}")  
    
        logging.info("Loading existing FAISS vector store from: %s", vector_store_path)  
        
        return FAISS.load_local(  
            vector_store_path,  
            self.embeddings,  
            allow_dangerous_deserialization=True  
        )  

    def load_vectorstore_blob(self, store_name: str) -> FAISS:  
        """  
        Load an existing FAISS vector store from Azure Blob Storage.  
    
        :param store_name: The name of the vector store (blob prefix).  
        :return: The loaded FAISS vector store instance.  
        """  
        # List of required files  
        required_files = ["index.faiss", "index.pkl"]  
        container_name = self.vector_store_directory
    
        with tempfile.TemporaryDirectory() as tmpdirname:  
            for filename in required_files:  
                blob_path = f"{store_name}/{filename}"  
                local_path = os.path.join(tmpdirname, filename)
    
                self.blob_manager.download_blob(container_name, blob_path, local_path)  
    
            # Load the vector store from the temporary directory  
            logging.info("Loading FAISS vector store from: %s", tmpdirname)  
            return FAISS.load_local(  
                tmpdirname,  
                self.embeddings,  
                allow_dangerous_deserialization=True  
            )    
  
    def add_documents_to_vectorstore(self, chunks: List[Dict], store_name: str) -> None:  
        """  
        Add new documents to an existing FAISS vector store.  
  
        :param chunks: A list of dictionaries containing document chunks.  
        :param store_name: The name of the existing vector store to update.  
        """  
        # Load the existing vector store  
        try:  
            vectorstore = self.load_vectorstore_blob(store_name)  
        except FileNotFoundError:  
            logging.error("Cannot add documents. Existing vector store not found.")  
            return  
  
        # Create documents from chunks  
        new_documents = self.create_documents(chunks)  
        if not new_documents:  
            logging.error("No valid documents were produced from chunks. Exiting process.")  
            return  
  
        # Add new documents to the existing vector store  
        vectorstore.add_documents(new_documents)  
        logging.info("New documents added to the vector store.")  
  
        # Save the updated vector store  
        self.save_vectorstore(vectorstore, store_name)  
  
    def get_all_documents(self, vectorstore: FAISS) -> List[Document]:  
        """  
        Load all documents from an existing FAISS vector store.  
    
        :param vectorestore: The FAISS vector store instance. 
        :return: A list of Document objects.  
        """  
        # The FAISS docstore is a dict keyed by IDs  
        documents = list(vectorstore.docstore._dict.values())  
        logging.info("Retrieved %d documents from vector store '%s'.", len(documents), vectorstore)  
        return documents  

    def get_unique_metadata_values_from_metadata_db(self, documents: List) -> Dict[str, List[str]]:  
        """  
        Get distince values of each metadata category.  
    
        Args:  
            documents (List): List of Document objects (each with .metadata and .page_content).  
    
        Returns:  
            Dict[str, List[str]]: medatacategory and list of values for the category.  
        """  
        grouped = defaultdict(list)  
        for doc in documents:  
            category = doc.metadata.get("metadata_category")  
            if category is not None:  
                grouped[category].append(doc.page_content)  
        return dict(grouped) 
  
    def get_unique_metadata_values_from_product_specs_db(self, documents: List ) -> Dict[str, List[str]]:  
        """  
        Collect unique values for specific metadata fields from a the Product vector db
    
        Args:  
            docs (List): List of Document objects (each with a .metadata attribute).  
            metadata_fields (List[str], optional): Fields to collect unique values for.  
                Defaults to the specified set.  
    
        Returns:  
            Dict[str, List[str]]: Mapping from field name to list of unique values.  
        """  
        
        metadata_fields = [  
            "Section",  
            "Sub section",  
            "equipment_category",  
            "equipment_subcategory",  
            "equipment_part",  
            "equipment_part_subcategory",  
            "product",  
            "manufacturer"  
        ]  
        unique_metadata = defaultdict(set)  
    
        for doc in documents:  
            for field in metadata_fields:  
                value = doc.metadata.get(field)  
                if value is not None and not (isinstance(value, float) and math.isnan(value)) and value != 'nan': 
                    unique_metadata[field].add(value)  
    
        return {key: list(values) for key, values in unique_metadata.items()}  

    def create_update_metadata_vector_db(self, unique_metadata: Dict[str, List[str]], store_name="metadata-db"):  
        """  
        Add new metadata values as documents to an existing FAISS vectorstore.  

        Args:  
            unique_metadata (Dict[str, List[str]]): Dict of metadata fields to unique values.  
            store_name (str): Name of the vectorstore blob.  
        Returns:  
            FAISS: The updated FAISS vectorstore.  
        """  
        # 1. Load existing vectorstore  
        try:  
            vector_db = self.load_vectorstore_blob(store_name)  
        except Exception as e:  
            # If not found, create a new one  
            self.logger.warning(f"Vectorstore {store_name} not found, creating new one. Error: {e}")  
            vector_db = None  
    
        # 2. Prepare new Document objects  
        docs = []  
        for key, values in unique_metadata.items():  
            for value in values:  
                docs.append(Document(  
                    page_content=value,  
                    metadata={"metadata_category": key}  
                ))  
    
        # 3. Add to vectorstore  
        if vector_db:  
            vector_db.add_documents(docs)  
        else:  
            vector_db = FAISS.from_documents(docs, self.embeddings)  

        # 4. Save back to blob  
        self.save_vectorstore_blob(vector_db, store_name)  
        self.logger.info(f"Added {len(docs)} new metadata documents to vectorstore {store_name}.")  
        return vector_db  

    def create_products_specs_db(self, chunks: List[Dict], store_name: str, document_metadata: Dict = None) -> None:  
        """  
        Process document chunks to build or update a FAISS vector store.  
        Automatically checks if the store exists — updates if found, creates if not.  
    
        :param chunks: A list of dictionaries containing document chunks.  
        :param store_name: The name for the saved vector store.  
        :param document_metadata: Additional metadata to merge with each document.  
        """  
        vector_store_path = f"{store_name}/index.faiss" 
    
        # Create documents from chunks  
        documents = self.create_documents(chunks, document_metadata or {})  
        if not documents:  
            logging.error("No valid documents were produced from chunks. Exiting process.")  
            return  
    
        if self.blob_manager.blob_exists(self.vector_store_directory, vector_store_path):  
            logging.info("Existing vector store found. Updating...")  
            try:  
                vectorstore = self.load_vectorstore_blob(store_name)  
            except FileNotFoundError:  
                logging.error("Vector store path exists but could not be loaded. Creating new store instead.")  
                vectorstore = self.build_vectorstore(documents)  
            else:  
                vectorstore.add_documents(documents)  
        else:  
            logging.info("No existing vector store found. Creating a new one...")  
            vectorstore = self.build_vectorstore(documents)  
    
        # Save the vector store  
        self.save_vectorstore_blob(vectorstore, store_name) 
        return vectorstore 
  
  