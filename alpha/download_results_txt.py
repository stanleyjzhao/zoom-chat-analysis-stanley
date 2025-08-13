#!/usr/bin/env python3

# importing required modules 
import cgi
import csv
import json
import html
from pathlib import Path
from zipfile import ZipFile 

# This script generates a tiny webpage based on the CGI standard
print("Content-Type: text/html")     # HTML is following
print()                              # blank line, end of headers

def write_zip(unique_id, table_name_arr, table_data_arr):

    # SANITIZE - Remove all non-ascii characters; escape html
    unique_id = unique_id.strip().encode('ascii', 'ignore').decode()
    unique_id = html.escape(unique_id)

    # SANITIZE - Remove all non-ascii characters; escape html
    for table_name in table_name_arr:
        table_name = table_name.strip().encode('ascii', 'ignore').decode()
        table_name = html.escape(table_name)

    # SANITIZE - Remove all non-ascii characters; escape html
    for table_data in table_data_arr:
        for table_row in table_data:
            for table_cell in table_row:
                table_cell = table_cell.strip().encode('ascii', 'ignore').decode()
                table_cell = html.escape(table_cell)

    # Create a new directory for analysis results
    temp_results_path = Path('./tmp/' + unique_id)
    try:
        temp_results_path.mkdir(parents='true')
    except FileExistsError:
        pass

    all_result_files = []
    table_total_data = zip(table_name_arr, table_data_arr)

    for curr_table_data in table_total_data:

        # Output file information
        output_file_name = curr_table_data[0] + '.txt'
        output_path = temp_results_path.joinpath(output_file_name)
        all_result_files.append(output_path)

        # Write the output to a csv file
        with open(output_path, 'w', newline='') as out_csv :

            # Create a csv writer object
            csv_writer = csv.writer(out_csv)

            # Write to csv
            for table_row in curr_table_data[1]:
                csv_writer.writerow(table_row)

    output_path = temp_results_path.joinpath('zoom_chat_log_analysis_results.zip')
    with ZipFile(output_path, 'w') as out_zip:
        for curr_result_path in temp_results_path.iterdir():
            if curr_result_path.suffix == '.txt':
                out_zip.write(curr_result_path, curr_result_path.name)

def write_csv(unique_id, table_name, table_data):

    # SANITIZE - Remove all non-ascii characters; escape html
    unique_id = unique_id.strip().encode('ascii', 'ignore').decode()
    unique_id = html.escape(unique_id)

    # SANITIZE - Remove all non-ascii characters; escape html
    table_name = table_name.strip().encode('ascii', 'ignore').decode()
    table_name = html.escape(table_name)

    # SANITIZE - Remove all non-ascii characters; escape html
    for table_row in table_data:
        for table_cell in table_row:
            table_cell = table_cell.strip().encode('ascii', 'ignore').decode()
            table_cell = html.escape(table_cell)

    # Create a new directory for analysis results
    temp_results_path = Path('./tmp/' + unique_id)
    try:
        temp_results_path.mkdir(parents='true')
    except FileExistsError:
        pass

    # Output file information
    output_file_name = table_name + '.txt'
    output_path = temp_results_path.joinpath(output_file_name)

    # Write the output to a csv file
    with open(output_path, 'w', newline='') as out_csv:

        # Create a csv writer object
        csv_writer = csv.writer(out_csv)

        # Write to csv
        for table_row in table_data:
            csv_writer.writerow(table_row)

def run():

    form = cgi.FieldStorage()

    if not form['unique_id']:
        return

    # Str
    unique_id = form['unique_id'].value

    if len(unique_id) != 36:
        return

    num_dashes = 0
    for x in unique_id:
        if x == '-':
            num_dashes += 1
    if num_dashes != 4:
        return

    # Single table download
    if 'table_name' in form and 'table_data' in form:

        # Str
        table_name = form['table_name'].value

        # JSON str
        table_data_json = form['table_data'].value

        # list
        table_data = json.loads(table_data_json)

        write_csv(unique_id, table_name, table_data)

    elif 'table_name_arr' in form and 'table_data_arr' in form:

        # Str
        table_name_arr_json = form['table_name_arr'].value

        # 
        table_name_arr = json.loads(table_name_arr_json)

        # JSON str
        table_data_arr_json = form['table_data_arr'].value

        # list
        table_data_arr = json.loads(table_data_arr_json)

        write_zip(unique_id, table_name_arr, table_data_arr)

if __name__ == '__main__':
    run()
