from flask import Flask, render_template , request
import requests #used to call apis (ncbi api)
import sqlite3
from datetime import datetime
import pandas as pd

app = Flask(__name__) #create flask application
# Database Setup
def init_db(): #intialized the database
    conn = sqlite3.connect('gene_data.db') #conn is a connection object , which conntect flask and database
    cursor = conn.cursor() #cursor , helps to execute sql code
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS searches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            gene_name TEXT,
            search_time TEXT
        )
    ''')
    conn.commit() #save changes
    conn.close()
init_db()

# Home Page Route
@app.route('/') #this is imp , / mean home page, it is route decorator
def home():
    return render_template('index.html')

# Analyze Route
@app.route('/analyze', methods=['POST'])
def analyze():
    gene = request.form['gene'].upper()
    # Save search into database
    conn = sqlite3.connect('gene_data.db')
    cursor = conn.cursor()
    cursor.execute("INSERT INTO searches (gene_name, search_time) VALUES (?, ?)",
                   (gene, datetime.now()))
    conn.commit()
    conn.close()
    # Step 1: Search gene IDs
    search_url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=gene&term={gene}[sym]+AND+Homo+sapiens[orgn]&retmode=json"
    try:
        search_response = requests.get(search_url)
        search_data = search_response.json()
    except Exception:
        return render_template("result.html", gene=gene, gene_data=None,error="API request failed")

    id_list = search_data.get("esearchresult", {}).get("idlist", [])
    if not id_list:
        return render_template("result.html", gene=gene, gene_data=None)

    gene_id = id_list[0]
    # Step 2: Get gene summary
    summary_url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=gene&id={gene_id}&retmode=json"
    try:
        summary_response = requests.get(summary_url)
        summary_data = summary_response.json()
    except Exception:
        return render_template("result.html", gene=gene, gene_data=None, error="Summary API failed")
    gene_result = summary_data.get("result", {}).get(gene_id, {})
    gene_data = {
        "name": gene_result.get("name"),
        "description": gene_result.get("description"),
        "chromosome": gene_result.get("chromosome"),
        "organism": gene_result.get("organism", {}).get("scientificname")
    }
    # Load drug dataset
    drug_df = pd.read_csv("drug_data.csv")

    # Normalize gene name for matching
    input_gene = gene.upper()

    # Filter drugs related to gene
    matched_drugs = drug_df[drug_df["gene_name"] == input_gene]

    drug_list = matched_drugs.to_dict(orient="records")

    # Generate AI-style summary
    if gene_data:
        ai_summary = f"""
        The gene {gene_data['name']} is located on chromosome {gene_data['chromosome']} 
        and is associated with {gene_data['description']}. 

        Based on internal drug association data, the gene shows therapeutic relevance 
        in conditions such as {', '.join([drug['indication'] for drug in drug_list])}.

        Targeted treatment strategies include drugs like 
        {', '.join([drug['drug_name'] for drug in drug_list])}.
        """
    else:
        ai_summary = None

    return render_template("result.html", gene=gene, gene_data=gene_data,drugs=drug_list,summary=ai_summary)
if __name__ == '__main__':
    app.run(debug=True)