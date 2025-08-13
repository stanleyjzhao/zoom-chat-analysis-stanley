# ##############################################################################
# Assumptions:
#   - All import statements are at the top of the file
#   - Web functions end in the _web keyword
#   - Command line functions end in the _cmdln keyword
#   - Shared functions do not contain special keywords
# ##############################################################################

from pathlib import Path
import argparse
import csv

# 
# import cgitb
# cgitb.enable()
# 

def run():

    # Command line parser to read data
    parser = argparse.ArgumentParser(description='Generate unique files based on input template' + 
        'Required arguments: template.py with template files.' + 
        'Optional arguments: none.' + 
        'Note: use _web to denote web files and _cmdline to denote local commandline files.'
    )
    parser.add_argument(
        'input_template',
        type=str,
        help='template.py Template file.'
    )

    # Get information from the commandline
    input_args = parser.parse_args()
    input_template_file_path = Path(input_args.input_template)

    for T in ['command_line', 'web_local', 'web']:

        output_file_name = None
        output_file_path = None

        if T == 'command_line':
            output_file_name = 'zoom_chat_analysis.py'
        elif T == 'web_local':
            output_file_name = 'zoom_chat_analysis_web_local.py'
        else:
            output_file_name = 'zoom_chat_analysis_web.py'

        output_file_path = Path('./' + output_file_name)

        with input_template_file_path.open(mode='r') as input_file, output_file_path.open(mode='w') as output_file:

            if T == 'web_local':
                output_file.write('#!c:/Python38/python.exe\n\n')
            elif T == 'web':
                output_file.write('#!/usr/bin/env python3\n\n')

            # Read until find the first import line
            curr_input_line = ''
            while 'import' not in curr_input_line:
                curr_input_line = input_file.readline()

            # Begins writing imports
            while 'import' in curr_input_line:

                if T == 'command_line' and any(x in curr_input_line for x in ['cgi']):
                    pass
                elif (T == 'web' or T == 'web_local') and any(x in curr_input_line for x in ['argparse']):
                    pass
                else: 
                    output_file.write(curr_input_line)
                curr_input_line = input_file.readline() # Concludes with <END IMPORTS> line

            if T in ['web', 'web_local']:
                output_file.write('\nimport cgitb\n')
                output_file.write('cgitb.enable()\n')

            # Finished import statements, if web need to setup CGI
            output_file.write('\n')
            if T == 'web_local' or T == 'web':
                output_file.write('# This script generates a tiny webpage based on the CGI standard\n')
                output_file.write('print("Content-Type: text/html")     # HTML is following\n')
                output_file.write('print()                              # blank line, end of headers\n')

            # Begin reading/writing the content of the file
            # FIXME assumes first line is valid

            flag_exclude_function = False
            flag_exclude_single_line = False
            # Used to only have 1 line break max in the file
            flag_prev_line_blank = False

            # Go through each file line and decide what to include or not
            for curr_input_line in input_file:

                # Reset the exclude function flag
                if flag_exclude_function and ('def ' in curr_input_line or '<MAIN>' in curr_input_line):
                    flag_exclude_function = False

                while '<SEPERATOR>' in curr_input_line or '<MAIN>' in curr_input_line:
                    curr_input_line = input_file.readline()

                if T == 'command_line' and not flag_exclude_function and not flag_exclude_single_line:

                    # Isolate web-only functions
                    if 'def ' in curr_input_line and '_web' in curr_input_line:
                        flag_exclude_function = True

                    # Isolte web-only function calls or variables
                    elif '_web' in curr_input_line:
                        flag_exclude_single_line = True

                if (T == 'web_local' or T == 'web') and not flag_exclude_function and not flag_exclude_single_line:

                    # Isolate command line-only functions
                    if 'def ' in curr_input_line and '_cmdln' in curr_input_line:
                        flag_exclude_function = True

                    # Isolte command line-only function calls or variables
                    elif '_cmdln' in curr_input_line:
                        flag_exclude_single_line = True

                if not flag_exclude_function and not flag_exclude_single_line:

                    # This would lead to two line breaks back-to-back
                    if curr_input_line.strip() == '' and flag_prev_line_blank:
                        pass
                    elif T == 'command_line':
                        output_file.write(curr_input_line.replace('_cmdln', ''))
                        flag_prev_line_blank = True if curr_input_line.strip() == '' else False
                    elif T == 'web_local' or T == 'web':
                        output_file.write(curr_input_line.replace('_web', ''))
                        flag_prev_line_blank = True if curr_input_line.strip() == '' else False

                flag_exclude_single_line = False
 
if __name__ == '__main__':
    run()
