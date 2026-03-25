import requests
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert as pg_insert
from models.customer import Customer

class IngestionService:
    """Service to handle data ingestion from Flask to PostgreSQL"""
    
    FLASK_API_URL = "http://mock-server:5000/api/customers"
    
    @staticmethod
    def fetch_from_flask(page: int = 1, limit: int = 100) -> dict:
        """
        Fetch customer data from Flask API
        
        Args:
            page: Page number
            limit: Number of records per page
            
        Returns:
            Dictionary with customer data and metadata
        """
        try:
            response = requests.get(
                IngestionService.FLASK_API_URL,
                params={"page": page, "limit": limit},
                timeout=10
            )
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            raise Exception(f"Failed to fetch data from Flask: {str(e)}")
    
    @staticmethod
    def fetch_all_customers() -> list:
        """
        Fetch all customers from Flask API with pagination
        
        Returns:
            List of all customer records
        """
        all_customers = []
        page = 1
        limit = 50
        
        while True:
            try:
                data = IngestionService.fetch_from_flask(page=page, limit=limit)
                customers = data.get("data", [])
                
                if not customers:
                    break
                
                all_customers.extend(customers)
                
                # Check if we've fetched all records
                total = data.get("total", 0)
                if len(all_customers) >= total:
                    break
                
                page += 1
            except Exception as e:
                raise Exception(f"Error during pagination: {str(e)}")
        
        return all_customers
    
    @staticmethod
    def upsert_customers(db: Session, customers: list) -> dict:
        """
        Upsert (update or insert) customers into PostgreSQL
        
        Args:
            db: Database session
            customers: List of customer dictionaries
            
        Returns:
            Dictionary with operation results
        """
        if not customers:
            return {
                "status": "success",
                "records_processed": 0,
                "records_inserted": 0,
                "records_updated": 0,
                "errors": []
            }
        
        inserted_count = 0
        updated_count = 0
        errors = []
        
        try:
            for customer_data in customers:
                try:
                    # Prepare data
                    customer_dict = {
                        "customer_id": customer_data.get("customer_id"),
                        "first_name": customer_data.get("first_name"),
                        "last_name": customer_data.get("last_name"),
                        "email": customer_data.get("email"),
                        "phone": customer_data.get("phone"),
                        "address": customer_data.get("address"),
                        "account_balance": float(customer_data.get("account_balance", 0.0)),
                    }
                    
                    # Parse dates if present
                    if customer_data.get("date_of_birth"):
                        from datetime import datetime as dt
                        customer_dict["date_of_birth"] = dt.strptime(
                            customer_data["date_of_birth"], "%Y-%m-%d"
                        ).date()
                    
                    # Check if customer exists
                    existing = db.query(Customer).filter(
                        Customer.customer_id == customer_dict["customer_id"]
                    ).first()
                    
                    if existing:
                        # Update existing customer
                        for key, value in customer_dict.items():
                            if value is not None:
                                setattr(existing, key, value)
                        updated_count += 1
                    else:
                        # Insert new customer
                        new_customer = Customer(**customer_dict)
                        db.add(new_customer)
                        inserted_count += 1
                
                except Exception as e:
                    errors.append({
                        "customer_id": customer_data.get("customer_id"),
                        "error": str(e)
                    })
            
            # Commit transaction
            db.commit()
            
            return {
                "status": "success",
                "records_processed": len(customers),
                "records_inserted": inserted_count,
                "records_updated": updated_count,
                "errors": errors if errors else None
            }
        
        except Exception as e:
            db.rollback()
            raise Exception(f"Failed to upsert customers: {str(e)}")
    
    @staticmethod
    def ingest_all(db: Session) -> dict:
        """
        Complete ingestion workflow: fetch from Flask and upsert to PostgreSQL
        
        Args:
            db: Database session
            
        Returns:
            Dictionary with operation results
        """
        try:
            # Fetch all customers from Flask
            customers = IngestionService.fetch_all_customers()
            
            # Upsert to PostgreSQL
            result = IngestionService.upsert_customers(db, customers)
            
            return result
        
        except Exception as e:
            return {
                "status": "error",
                "message": str(e),
                "records_processed": 0
            }
