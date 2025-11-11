import os  
import urllib.parse  
import tempfile  
import pandas as pd  
import logging  
  
# OpenTelemetry imports for Azure Monitor logging  
from opentelemetry import trace  
from opentelemetry.sdk.resources import SERVICE_NAME, Resource  
from opentelemetry.sdk.trace import TracerProvider  
from opentelemetry.sdk.trace.export import BatchSpanProcessor  
from azure.monitor.opentelemetry.exporter import AzureMonitorTraceExporter  
from opencensus.ext.azure.log_exporter import AzureLogHandler  
  
# Import helper modules  
from helpers.blob_helper import AzureBlobManager  
from helpers.ocr_helper import DocumentOCRProcessor  
from helpers.markdown_parser import chunk_by_section_and_subsection  
from helpers.vectorizer import VectorStoreBuilder
from config import ConfigManager   
  
class VectorIndexPipeline: 
     
    def __init__(self):
      
        # Set up logging and tracing  
        self.tracer, self.logger = self.setup_logging(applicationinsights_connection_string)  
        
        # Initialize all helper modules here  
        self.config_manager = ConfigManager(self.logger)
        
        self.blob_manager = AzureBlobManager(self.logger, self.config_manager)  
         
        self.vector_builder = VectorStoreBuilder(self.logger, self.config_manager, self.blob_manager)  

        applicationinsights_connection_string = self.config_manager.get_applicationinsights_secrets()
        
  
    def setup_logging(self, connection_string):  
        # Tracing setup  
        resource = Resource(attributes={  
            SERVICE_NAME: "vector-index-pipeline"  
        })  
        trace.set_tracer_provider(TracerProvider(resource=resource))  
        tracer = trace.get_tracer(__name__)  
  
        # Azure Monitor tracing exporter  
        exporter = AzureMonitorTraceExporter(  
            connection_string=connection_string  
        )  
        span_processor = BatchSpanProcessor(exporter)  
        trace.get_tracer_provider().add_span_processor(span_processor)  
  
        # Logging setup with AzureLogHandler (opencensus)  
        logger = logging.getLogger()  
        logger.setLevel(logging.INFO)  
        logger.addHandler(  
            AzureLogHandler(connection_string=connection_string)  
        )  
        logging.basicConfig(format='%(asctime)s %(levelname)s %(name)s %(message)s')  
  
        return tracer, logger  
  
    def process_document(self, row):  
        """Download a product specification document, extract and chunk its OCR text,  
        and build its vector store representation."""  
        # Prepare document metadata dictionary  
        document_metadata = {  
            "file_name": row["file_name"],  
            "blob_path": row["blob_path"],  
            "equipment_category": row["equipment_category"],  
            "equipment_subcategory": row["equipment_subcategory"],  
            "equipment_part": row["equipment_part"],  
            "equipment_part_subcategory": row["equipment_part_subcategory"],  
            "product": row["product"],  
            "manufacturer": row["manufacturer"],  
            "document": row["document"],  
            "is_required_for_cde": row["is_required_for_cde"]  
        }  
  
        # Prepare blob download parameters  
        container_name = "bid-takeoff"  
        file_name = row["file_name"]  
        blob_path = urllib.parse.unquote(row["blob_path"])  
        base_url = "https://stcoilaidevqaeastus2ywfh.blob.core.windows.net/bid-takeoff/"  
        blob_directory = os.path.dirname(blob_path.replace(base_url, ""))  
        blob_name = os.path.join(blob_directory, file_name)  
  
        # Prepare local directories for downloads and archives   
        archive_directory = os.path.join("raw_ocr_data", blob_directory)  
  
        # Extract OCR text from the document using Doc Intelligence  
        document_processor = DocumentOCRProcessor(archive_directory)  
        ocr_text = document_processor.process_file(blob_name)  
        markdown_text = ocr_text.content  
  
        # Chunk the markdown text into sections/subsections  
        chunks = chunk_by_section_and_subsection(markdown_text)  
        logging.info(f"Parsed markdown text into {len(chunks)} chunks.")  
  
        # Build the vector store for the processed document  
        products_specs_db = self.vector_builder.create_products_specs_db(chunks, self.vector_store_name, document_metadata)  
        logging.info(f"Vector store created for {file_name}")  
  
        return products_specs_db  
  
    def update_metadata_db(self, products_specs_db):  
        """Update the metadata vector database with any new metadata values from the current batch."""  
        # Load current metadata DB  
        metadata_db = self.vector_builder.load_vectorstore_blob("metadata-db")  
        metadata_db_documents = self.vector_builder.get_all_documents(metadata_db)  
        unique_metadata_values = self.vector_builder.get_unique_metadata_values_from_metadata_db(metadata_db_documents)  
  
        # Get unique metadata from product specs DB  
        products_db_documents = self.vector_builder.get_all_documents(products_specs_db)  
        unique_metadata_values_products_db = self.vector_builder.get_unique_metadata_values_from_product_specs_db(products_db_documents)  
  
        # For each metadata key, check for new entries and update DB as needed  
        for key in unique_metadata_values.keys():  
            set1 = set(unique_metadata_values[key])  
            set2 = set(unique_metadata_values_products_db[key])  
            new_metadata = list(set2 - set1)  
            if new_metadata:  
                logging.info(f"New metadata found for key {key}: {new_metadata}")  
                metadata_db = self.vector_builder.create_update_metadata_vector_db(new_metadata)  
        logging.info("Metadata db updated.")  
  
    def run(self):  
        """Orchestrates the entire pipeline: downloads metadata, processes each document,  
        builds vector stores, and updates the metadata database."""  
        with self.tracer.start_as_current_span("main-product-spec-pipeline"):  
            # Download metadata CSV to a temporary file  
            with tempfile.NamedTemporaryFile(delete=False) as temp_file:  
                temp_file_path = temp_file.name  
            self.blob_manager.download_blob("vector-db", "bid_take_off_internal_docs.csv", temp_file_path)  
  
            # Load CSV into DataFrame  
            df = pd.read_csv(temp_file_path)  

            #TODO remove
            print(len(df))
  
            # Filter out documents already added to the index  
            df = df[df["added_to_index"].str.lower() != 'yes']

            #TODO remove
            print(len(df))  
  
            # Process each new document and update the metadata-db  
            for i, row in df.iterrows():  
                try:  
                    products_specs_db = self.process_document(row)  
                    self.update_metadata_db(products_specs_db)  
                except Exception as e:  
                    logging.error(f"Error processing document {row['file_name']}: {e}")  
  
if __name__ == "__main__":   
    pipeline = VectorIndexPipeline()  
    pipeline.run()  