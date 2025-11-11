import os  
import uuid  
import logging  
import tempfile
import math
from typing import List, Dict
from collections import defaultdict   
from langchain_community.vectorstores import AzureSearch
from langchain_core.documents import Document  
  
  
class VectorStoreBuilder:  
    """  
    A class to build and update an Azure Search vector store from document chunks.
    """  
  
    def __init__(self, logger, config_manager, blob_manager):
        """  
        Initialize the VectorStoreBuilder.  
        """  
        self.config_manager = config_manager
        self.embeddings = self.config_manager.get_embeddings()  
        self.azure_search_endpoint, self.azure_search_key = self.config_manager.get_azure_search_secrets()
        self.product_specs_index_name = self.config_manager.get_product_specs_index_name()
        self.metadata_index_name = self.config_manager.get_metadata_index_name()
        self.blob_manager = blob_manager
  
        # Configure logging  
        logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")  
  
        # Initialize AzureSearch clients
        self.product_specs_vector_store = AzureSearch(
            azure_search_endpoint=self.azure_search_endpoint,
            azure_search_key=self.azure_search_key,
            index_name=self.product_specs_index_name,
            embedding_function=self.embeddings.embed_query,
        )

        self.metadata_vector_store = AzureSearch(
            azure_search_endpoint=self.azure_search_endpoint,
            azure_search_key=self.azure_search_key,
            index_name=self.metadata_index_name,
            embedding_function=self.embeddings.embed_query,
        )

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

    def create_update_metadata_vector_db(self, unique_metadata: Dict[str, List[str]]):
        """  
        Add new metadata values as documents to the Azure Search metadata index.

        Args:  
            unique_metadata (Dict[str, List[str]]): Dict of metadata fields to unique values.  
        """  
        docs = []  
        for key, values in unique_metadata.items():  
            for value in values:  
                docs.append(Document(  
                    page_content=value,  
                    metadata={"metadata_category": key}  
                ))  

        if docs:
            self.metadata_vector_store.add_documents(documents=docs)
            logging.info(f"Added {len(docs)} new metadata documents to vector store {self.metadata_index_name}.")

    def create_products_specs_db(self, chunks: List[Dict], document_metadata: Dict = None):
        """  
        Process document chunks to build or update the Azure Search product specs index.
    
        :param chunks: A list of dictionaries containing document chunks.  
        :param document_metadata: Additional metadata to merge with each document.  
        """  
        documents = self.create_documents(chunks, document_metadata or {})  
        if not documents:  
            logging.error("No valid documents were produced from chunks. Exiting process.")  
            return  

        self.product_specs_vector_store.add_documents(documents=documents)
        logging.info(f"Added {len(documents)} new documents to vector store {self.product_specs_index_name}.")

    def get_all_documents(self, vector_store_type: str) -> List[Document]:
        """
        Load all documents from an Azure Search index.
        :param vector_store_type: The type of vector store to query ('product_specs' or 'metadata').
        :return: A list of Document objects.
        """
        if vector_store_type == 'product_specs':
            search_client = self.product_specs_vector_store.client
        elif vector_store_type == 'metadata':
            search_client = self.metadata_vector_store.client
        else:  
            raise ValueError("Invalid vector_store_type. Must be 'product_specs' or 'metadata'.")

        results = search_client.search(search_text="*")
        documents = []
        for page in results.by_page():
            for result in page:
                documents.append(Document(page_content=result.pop('content'), metadata=result))
        logging.info("Retrieved %d documents from vector store.", len(documents))
        return documents

  
