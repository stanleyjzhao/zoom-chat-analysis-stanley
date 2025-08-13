#!c:/Python38/python.exe

# importing required modules 
import cgi
import csv
import json
from pathlib import Path
from zipfile import ZipFile 

# This script generates a tiny webpage based on the CGI standard
print("Content-Type: text/html")     # HTML is following
print()                              # blank line, end of headers

def delete_dir_tree(base_path):
    for child in base_path.glob('*'):
        if child.is_file():
            child.unlink()
        else:
            delete_dir_tree(child)
    base_path.rmdir()

def delete_temp_results(unique_id):

    # Create a new directory for analysis results
    temp_results_path = Path('./tmp/' + unique_id)
    delete_dir_tree(temp_results_path)

def run():

    form = cgi.FieldStorage()

    if not form['unique_id']:
        return

    # Str
    unique_id = form['unique_id'].value

    delete_temp_results(unique_id) 

if __name__ == '__main__':
    run()
