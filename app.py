from flask import Flask, request, jsonify, render_template, session, redirect, url_for
from flask_cors import CORS
import fitz  # PyMuPDF
import json
import requests
import os

# Set up Flask app
app = Flask(__name__, static_url_path='/static', static_folder='static')
CORS(app)
app.secret_key = 'a_very_secure_random_secret_key_here'
app.config['TEMPLATES_AUTO_RELOAD'] = True

# HuggingFace API details
API_TOKEN = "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"
API_URL = "https://router.huggingface.co/novita/v3/openai/chat/completions"
headers = {
    "Authorization": f"Bearer {API_TOKEN}",
    "Content-Type": "application/json"
}

# Extract text from PDF
def extract_text_from_pdf(pdf_path):
    doc = fitz.open(pdf_path)
    text = ""
    for page in doc:
        text += page.get_text()
    return text

# Query HuggingFace Model using updated API format
def query_hf_model(prompt):
    payload = {
        "messages": [
            {
                "role": "user",
                "content": prompt
            }
        ],
        "model": "deepseek/deepseek-v3-0324"
    }

    try:
        response = requests.post(API_URL, headers=headers, json=payload, timeout=60)
        response.raise_for_status()  # Raise an error for bad responses (4xx or 5xx)
        
        # Check if the response contains valid content
        generated_text = response.json()["choices"][0]["message"]["content"].strip()
        
        # Attempt to parse the generated text as JSON
        try:
            json_output = json.loads(generated_text)
            return json.dumps(json_output, indent=4)  # Pretty-print the JSON
        except json.JSONDecodeError as e:
            return f"Error decoding JSON: {e}\nGenerated text:\n{generated_text}"
    except requests.exceptions.RequestException as e:
        return f"An error occurred: {e}"

# Route to handle file upload and processing
@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")

@app.route("/upload", methods=["POST"])
def upload_pdf():
    file = request.files['file']
    if file:
        filename = file.filename
        print(f"Uploaded file: {filename}")  # Log filename
        uploads_folder = os.path.join(os.getcwd(), "uploads")
        if not os.path.exists(uploads_folder):
            os.makedirs(uploads_folder)
        filepath = os.path.join(uploads_folder, filename)
        file.save(filepath)
        
        # Extract text from PDF
        text = extract_text_from_pdf(filepath)
        print(f"Extracted Text from PDF: {text[:200]}...")  # Log part of the extracted text

        # Build structured prompt
        prompt = f"""You are a layout engine. Convert the following design instructions into structured JSON layout data. 
                    Please ensure the JSON format is clean and properly structured. Do not include any markdown or code block markers (```). 

Please ensure to send only IN JSON format is clean , properly structured, and calculated according to the following rules:

### 1. **Text Element Y-Position Calculation**:
   - **Font Size**: The font size of each text element (e.g., title, subtitle) will determine the height of the text box.
   - **Line Height**: The line height depends on the font family and size:
     - For "Free Sans": Line height is 1.33 if the font size is less than 40, otherwise 1.40.
     - For "Roboto": Line height is always 1.33, regardless of font size.
   - **Text Box Height**: Text box height is calculated as the font size multiplied by the line height, and then multiplied by the number of lines (max lines or based on the content).
   - **Y Position Calculation**:
     - If the `y` is provided from the bottom, calculate the position as follows:
       ```
       y_from_bottom = Total Height - y_position - (font_size * line_height * number_of_lines)
       ```
     - If the `y` is provided from the top, use the given `y_position` directly.

### 2. **Text Element Layout**:
   - For each element like `text-segment` which is title or subtitle or description or cta, and their respective `font`, `size`, `position`, `alignment`, `color`, calculate the position and size based on the above rules.
   - Ensure that the title and subtitle are positioned accordingly. The `y` position for the subtitle is calculated relative to the title if no explicit `y` is given for the subtitle.
   - For a given text element, the calculated height (based on font size and line height) should be added or subtracted from the `y` to determine the final position.
### 3. Include key named text inside it and name it just like it header of it like title for title 
# 4. calculate the positions correctly tell how you calculated the positions for

Here are the design instructions:

{text}

Output only the following JSON keys don't include any other name just obj including all this: 'title', 'subtitle', 'font', 'size', 'position', 'alignment', 'max_lines', 'color'. Ensure the 'y' position is calculated based on the above rules. No other text, code blocks, or markdown should be included in the response.
    The JSON should be structured exactly as follows:

    
        "widget": obj
            "name": "Widget 1",
            "text_styles": 
                "subtitle": obj
                    "font_family": "Roboto",
                    "font_style": "Medium",
                    "font_size": 16,
                    "max_lines": 1,
                    "min_lines": 0,
                    "alignment": "Bottom&Left"
                    "text": "subtitle",
                    "positions":obj
                       "x": "//calculate it from image"
                       "y": "title+8+ line height of title"
                    
                ,
                "title": obj
                    "font_family": "Free sans",
                    "font_style": "Bold",
                    "font_size": 44,
                    "max_lines": 3,
                    "min_lines": 1,
                    "alignment": "Bottom&Left"
                    "text":"title"
                    "positions":obj
                       "x": "//calculate it from image"
                       "y": "//based on from top or bottom calculate this Refer this Text Element Y-Position Calculation"
                    
                ,
                "description": obj
                    "font_family": "Roboto",
                    "font_style": "Regular",
                    "font_size": 18,
                    "max_lines": 3,
                    "min_lines": 0,
                    "alignment": "Top&Left"
                    "text": "description"
                    "positions":
                       "x": "//calculate it from image"
                       "y": "//based on from top or bottom calculate this"
                    
                
            
            "text_requirements": obj
                "subtitle_is_optional": "true",
                "description_is_optional": "true",
                "combined_max_lines": 4
            ,
           
        
    

    Ensure the 'y' position is calculated based on the above rules.
"""

        # Call Hugging Face model
        model_response = query_hf_model(prompt)
        print("Model Response:", model_response)

        # Extract model output
        if isinstance(model_response, str) and model_response.startswith("{"):
            try:
                # Parse and clean the response if it's a valid JSON string
                layout_json = json.loads(model_response)
                print("Layout JSON:", layout_json)
                
                # Store layout in session and redirect
                if layout_json:
                    session['layout'] = layout_json
                    return redirect(url_for('generate_template', _scheme='http', _external=True))  # Redirect to the generate-template page
                else:
                    return jsonify({"error": "Layout data not found"})
            except json.JSONDecodeError as e:
                return jsonify({"error": "Invalid JSON in model response", "details": str(e)})
        else:
            return jsonify({"error": "Unexpected model response", "details": model_response})

    return jsonify({"error": "No file uploaded"})

@app.route("/generate-template")
def generate_template():
    layout_json = session.get('layout')  # Retrieve layout from session
    if layout_json:
        return render_template("generate-template-react.html")
    else:
        return jsonify({"error": "Layout data not found"})

@app.route('/api/layout')
def get_layout():
    layout_json = session.get('layout')
    return jsonify(layout_json)

if __name__ == "__main__":
    app.run(debug=True)
