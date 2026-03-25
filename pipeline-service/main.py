from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from datetime import datetime
from typing import Optional

from database import init_db, get_db
from models.customer import Customer
from services.ingestion import IngestionService

# Initialize FastAPI app
app = FastAPI(
    title="Customer Data Pipeline API",
    description="FastAPI service for ingesting and retrieving customer data",
    version="1.0.0"
)

# Initialize database tables on startup
@app.on_event("startup")
async def startup_event():
    """Initialize database on startup"""
    try:
        init_db()
        print("Database initialized successfully")
    except Exception as e:
        print(f"Error initializing database: {str(e)}")

@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "fastapi-pipeline",
        "timestamp": datetime.now().isoformat()
    }

@app.post("/api/ingest")
async def ingest_data(db: Session = Depends(get_db)):
    """
    Ingest customer data from Flask API into PostgreSQL
    
    - Fetches all customers from Flask
    - Upserts them into PostgreSQL
    - Returns processing results
    """
    try:
        result = IngestionService.ingest_all(db)
        
        if result.get("status") == "success":
            return JSONResponse(status_code=200, content=result)
        else:
            return JSONResponse(
                status_code=500,
                content={
                    "status": "error",
                    "message": result.get("message", "Ingestion failed"),
                    "records_processed": result.get("records_processed", 0)
                }
            )
    
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "message": f"Ingestion failed: {str(e)}",
                "records_processed": 0
            }
        )

@app.get("/api/customers")
async def get_customers(
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(10, ge=1, le=100, description="Number of records per page"),
    db: Session = Depends(get_db)
):
    """
    Get paginated list of customers from PostgreSQL
    
    Query Parameters:
    - page: Page number (default: 1)
    - limit: Records per page (default: 10, max: 100)
    """
    try:
        # Calculate offset
        offset = (page - 1) * limit
        
        # Get total count
        total = db.query(Customer).count()
        
        # Get paginated results
        customers = db.query(Customer) \
            .offset(offset) \
            .limit(limit) \
            .all()
        
        # Convert to dictionaries
        customers_data = [customer.to_dict() for customer in customers]
        
        return {
            "data": customers_data,
            "total": total,
            "page": page,
            "limit": limit,
            "total_pages": (total + limit - 1) // limit
        }
    
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve customers: {str(e)}"
        )

@app.get("/api/customers/{customer_id}")
async def get_customer(
    customer_id: str,
    db: Session = Depends(get_db)
):
    """
    Get a single customer by ID
    
    Path Parameters:
    - customer_id: The unique customer ID
    """
    try:
        customer = db.query(Customer).filter(
            Customer.customer_id == customer_id
        ).first()
        
        if not customer:
            raise HTTPException(
                status_code=404,
                detail=f"Customer with ID '{customer_id}' not found"
            )
        
        return customer.to_dict()
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve customer: {str(e)}"
        )

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "Customer Data Pipeline API",
        "version": "1.0.0",
        "endpoints": {
            "health": "/api/health",
            "ingest": "POST /api/ingest",
            "customers_list": "GET /api/customers",
            "customer_detail": "GET /api/customers/{customer_id}"
        }
    }

@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Custom HTTP exception handler"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.detail,
            "status": "error"
        }
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
