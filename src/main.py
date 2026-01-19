from fastapi import FastAPI, File, UploadFile, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import json
import csv
import os
import io
import time
from typing import List, Dict, Any
from datetime import datetime
import pandas as pd
import re

app = FastAPI(title="Payroll Commission API", version="1.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Load configuration
import os
# Determine the correct base directory based on whether we're in Docker or local development
current_file = os.path.abspath(__file__)
if '/app/' in current_file:
    # Running in Docker container
    base_dir = '/app'
else:
    # Running locally - go up 3 levels from src/main.py to project root
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(current_file)))

# Check if config files exist in the expected location, if not try erp_backend/config
config_path = os.path.join(base_dir, "config", "settings.json")
translations_path = os.path.join(base_dir, "config", "translations.json")

if not os.path.exists(config_path):
    # Try alternative path in erp_backend directory
    config_path = os.path.join(base_dir, "erp_backend", "config", "settings.json")
    translations_path = os.path.join(base_dir, "erp_backend", "config", "translations.json")

with open(config_path, 'r') as f:
    config = json.load(f)

with open(translations_path, 'r') as f:
    translations = json.load(f)

# Store uploaded data
uploaded_data = {}
calculation_results = {}


@app.get("/health")
def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}


@app.get("/config")
def get_config():
    """Get configuration for frontend"""
    return {
        "commission_tiers": config["commission_tiers"],
        "tax_tiers": config["tax_tiers"],
        "validation": config["validation"]
    }


@app.get("/translations/{language}")
def get_translations(language: str = "en"):
    """Get translations for a specific language"""
    if language not in translations:
        language = "en"
    return translations[language]


@app.get("/templates")
def list_templates():
    """List available CSV templates"""
    templates_dir = os.path.join(base_dir, "config", "templates")
    return {
        "templates": [
            {
                "id": "schema_a",
                "name": "Schema A - Sales Input",
                "filename": "sales_input_template.csv"
            },
            {
                "id": "schema_b",
                "name": "Schema B - Full Payroll",
                "filename": "full_payroll_template.csv"
            }
        ]
    }


@app.get("/template/{template_id}")
def download_template(template_id: str):
    """Download a CSV template"""
    # Try to find template files in both possible locations
    template_map = {
        "schema_a": ("schema_a.csv", "sales_input_template.csv"),
        "schema_b": ("schema_b.csv", "full_payroll_template.csv"),
    }
    
    if template_id not in template_map:
        raise HTTPException(status_code=404, detail="Template not found")
    
    template_filename, download_filename = template_map[template_id]

    # Try to find the template file in possible locations
    possible_paths = [
        os.path.join(base_dir, "config", "templates", template_filename),
        os.path.join(base_dir, "erp_backend", "config", "templates", template_filename)
    ]

    file_path = None
    for path in possible_paths:
        if os.path.exists(path):
            file_path = path
            break

    if not file_path:
        raise HTTPException(status_code=404, detail="Template file not found")
    
    return FileResponse(
        path=file_path,
        filename=download_filename,
        media_type="text/csv"
    )


@app.post("/upload")
async def upload_csv(file: UploadFile = File(...), schema_type: str = "schema_a"):
    """Upload and validate CSV file"""
    try:
        contents = await file.read()
        df = pd.read_csv(io.BytesIO(contents))
        
        # Validate based on schema
        errors = validate_csv(df, schema_type)
        
        if errors:
            return JSONResponse(
                status_code=400,
                content={
                    "status": "error",
                    "message": "Format Error",
                    "errors": errors
                }
            )
        
        # Store the data
        uploaded_data['current'] = df.to_dict('records')
        uploaded_data['schema'] = schema_type
        
        return {
            "status": "success",
            "message": "File Uploaded Successfully",
            "rows_uploaded": len(df)
        }
    
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


def validate_csv(df: pd.DataFrame, schema_type: str) -> List[Dict[str, Any]]:
    """Validate CSV data against schema"""
    errors = []
    validation_rules = config["validation"]
    
    required_cols = {
        "schema_a": ["name", "email", "position", "group", "sales_amount"],
        "schema_b": ["name", "email", "position", "group", "sales_commission", "reimbursement", "ot"]
    }
    
    cols = required_cols.get(schema_type, [])
    
    # Check required columns
    for col in cols:
        if col not in df.columns:
            errors.append({
                "row": "header",
                "column": col,
                "error": f"Missing required column: {col}"
            })
    
    # Validate rows
    for idx, row in df.iterrows():
        row_num = idx + 2  # CSV row numbers start at 2 (after header)
        
        if "email" in df.columns:
            email = str(row.get("email", ""))
            if not re.match(validation_rules["email_regex"], email):
                errors.append({
                    "row": row_num,
                    "column": "email",
                    "error": "Invalid email format"
                })
        
        if "sales_amount" in df.columns:
            sales = str(row.get("sales_amount", ""))
            if not sales.replace(".", "", 1).isdigit():
                errors.append({
                    "row": row_num,
                    "column": "sales_amount",
                    "error": "Contains text (numbers only)"
                })
        
        if "group" in df.columns:
            group = row.get("group")
            if group not in validation_rules["allowed_groups"]:
                errors.append({
                    "row": row_num,
                    "column": "group",
                    "error": f"Value '{group}' is invalid (allow {validation_rules['allowed_groups']})"
                })
    
    return errors


@app.post("/calculate/commission")
async def calculate_commission(simulate_timeout: bool = False):
    """Calculate sales commissions"""
    if simulate_timeout:
        # Simulate timeout for testing retry logic
        raise HTTPException(status_code=500, detail="Calculation timeout")
    
    if 'current' not in uploaded_data:
        raise HTTPException(status_code=400, detail="No data uploaded")
    
    try:
        df = pd.DataFrame(uploaded_data['current'])
        tiers = config["commission_tiers"]
        
        results = []
        for _, row in df.iterrows():
            sales_amount = float(row.get('sales_amount', 0))
            
            # Determine commission based on tiers
            if sales_amount < tiers['tier_1_threshold']:
                commission = 0
            elif sales_amount < tiers['tier_2_threshold']:
                commission = sales_amount * tiers['tier_1_rate']
            else:
                commission = sales_amount * tiers['tier_2_rate']
            
            result_row = dict(row)
            result_row['calculated_commission'] = round(commission, 2)
            results.append(result_row)
        
        calculation_results['commission'] = results
        
        return {
            "status": "success",
            "message": "Calculation Complete",
            "results": results
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/calculate/tax")
async def calculate_tax():
    """Calculate salary tax"""
    if 'current' not in uploaded_data:
        raise HTTPException(status_code=400, detail="No data uploaded")
    
    try:
        df = pd.DataFrame(uploaded_data['current'])
        tiers = config["tax_tiers"]
        
        results = []
        for _, row in df.iterrows():
            sales_amount = float(row.get('sales_amount', 0))
            
            # Determine tax based on tiers
            if sales_amount < tiers['tier_1_threshold']:
                tax = 0
            elif sales_amount < tiers['tier_2_threshold']:
                tax = sales_amount * tiers['tier_1_rate']
            else:
                tax = sales_amount * tiers['tier_2_rate']
            
            result_row = dict(row)
            result_row['calculated_tax'] = round(tax, 2)
            results.append(result_row)
        
        calculation_results['tax'] = results
        
        return {
            "status": "success",
            "message": "Tax Calculation Complete",
            "results": results
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/download/results")
def download_results(result_type: str = "commission"):
    """Download calculation results as CSV"""
    if result_type not in calculation_results:
        raise HTTPException(status_code=404, detail="No results available")
    
    try:
        results = calculation_results[result_type]
        df = pd.DataFrame(results)
        
        # Create CSV in memory
        output = io.StringIO()
        df.to_csv(output, index=False)
        
        # Create a proper response
        output_bytes = output.getvalue().encode('utf-8')
        
        return {
            "status": "success",
            "data": results,
            "filename": f"processed_payroll_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/status")
def get_status():
    """Get current application status"""
    return {
        "data_uploaded": 'current' in uploaded_data,
        "rows_count": len(uploaded_data.get('current', [])),
        "calculations_available": list(calculation_results.keys())
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8009)
