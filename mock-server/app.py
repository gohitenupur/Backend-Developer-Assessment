from flask import Flask, request, jsonify
import json
import os
from datetime import datetime

app = Flask(__name__)

# Load customers data from JSON file
CUSTOMERS_FILE = os.path.join(os.path.dirname(__file__), 'data', 'customers.json')

def load_customers():
    """Load customers from JSON file"""
    try:
        with open(CUSTOMERS_FILE, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        return []

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy",
        "service": "flask-mock-server",
        "timestamp": datetime.now().isoformat()
    }), 200

@app.route('/api/customers', methods=['GET'])
def get_customers():
    """Get paginated list of customers"""
    try:
        # Get pagination parameters
        page = request.args.get('page', 1, type=int)
        limit = request.args.get('limit', 10, type=int)
        
        # Validate pagination parameters
        if page < 1:
            page = 1
        if limit < 1 or limit > 100:
            limit = 10
        
        # Load customers
        customers = load_customers()
        total = len(customers)
        
        # Calculate offset
        offset = (page - 1) * limit
        
        # Get paginated data
        paginated_customers = customers[offset:offset + limit]
        
        return jsonify({
            "data": paginated_customers,
            "total": total,
            "page": page,
            "limit": limit,
            "total_pages": (total + limit - 1) // limit
        }), 200
    
    except Exception as e:
        return jsonify({
            "error": str(e),
            "message": "Failed to retrieve customers"
        }), 500

@app.route('/api/customers/<customer_id>', methods=['GET'])
def get_customer(customer_id):
    """Get single customer by ID"""
    try:
        customers = load_customers()
        
        # Find customer by ID
        customer = next((c for c in customers if c['customer_id'] == customer_id), None)
        
        if not customer:
            return jsonify({
                "error": "Customer not found",
                "customer_id": customer_id
            }), 404
        
        return jsonify(customer), 200
    
    except Exception as e:
        return jsonify({
            "error": str(e),
            "message": "Failed to retrieve customer"
        }), 500

@app.errorhandler(404)
def not_found(error):
    """Handle 404 errors"""
    return jsonify({
        "error": "Not Found",
        "message": "The requested endpoint does not exist"
    }), 404

@app.errorhandler(500)
def server_error(error):
    """Handle 500 errors"""
    return jsonify({
        "error": "Internal Server Error",
        "message": "An unexpected error occurred"
    }), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
