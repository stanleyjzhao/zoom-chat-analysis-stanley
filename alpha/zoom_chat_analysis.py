import csv
import os
import uuid
import re
import html
import argparse
import datetime as dt
from datetime import date, datetime, time
from pathlib import Path
from collections import Counter, defaultdict


# This script generates a tiny webpage based on the CGI standard
# print("Content-Type: text/html")     # HTML is following
# print()                              # blank line, end of headers

##################################################
# CLASS DECLARATIONS
##################################################

class ChatEntry:
    def __init__(self, author, anon_author_id, message, timestamp, raw_chat_line):
        self.author = author
        self.anon_author_id = anon_author_id
        self.message = message
        self.timestamp = timestamp
        self.raw_chat_line = raw_chat_line

##################################################
# READ/WRITE FUNCTIONS #
##################################################

def read_chat_log_file(chat_log_file):

    """ Create a list of the sample uploaded chat log in local memory.
    
        Parameters
        ----------
        chat_log_file : `pathlib.Path`: 
            Path to the upload file
    
        Returns
        -------
        full_chat_log : `list` [`ChatEntry`]
            List of all zoom chat log entries stored as ChatEntry objects.
    """

    full_chat_log = []

    with open(chat_log_file, encoding='utf-8', errors='ignore') as reader:

        # Read the first line of the file -- continue until non-empty line
        chat_log_first_line = reader.readline().strip()
        while chat_log_first_line == '':
            chat_log_first_line = reader.readline().strip()

        # SANITIZE - Remove all non-ascii characters; escape html
        chat_log_first_line = chat_log_first_line.encode('ascii', 'ignore').decode()
        chat_log_first_line = html.escape(chat_log_first_line)

        # Init variables to begin data algorithm
        chat_timestamp = get_timestamp(chat_log_first_line)
        user_name = get_user_name(chat_log_first_line)
        anon_user_id = hash_user_id(user_name)
        chat_message = get_chat_message(chat_log_first_line)
        chat_text_line_raw = get_chat_message(chat_log_first_line, True)

        for text_line in reader:

            # If empty line, nothing to read
            if text_line.strip() == '':
                continue

            # SANITIZE - Remove all non-ascii characters; escape html
            text_line = text_line.strip().encode('ascii', 'ignore').decode()
            text_line = html.escape(text_line)

            curr_chat_timestamp = get_timestamp(text_line)

            # If valid message
            if curr_chat_timestamp != None:
                full_chat_log.append(ChatEntry(user_name, anon_user_id, chat_message, chat_timestamp, chat_text_line_raw))
        
                user_name = get_user_name(text_line)
                anon_user_id = hash_user_id(user_name)
                chat_timestamp = get_timestamp(text_line)
                chat_message = get_chat_message(text_line)
                chat_text_line_raw = get_chat_message(text_line, True)

            # Message continued onto multiple lines
            else:
                chat_message += get_chat_message(text_line, True)
                chat_text_line_raw = get_chat_message(text_line, True)
    
    # Append the final object to the list
    full_chat_log.append(ChatEntry(user_name, anon_user_id, chat_message, chat_timestamp, chat_text_line_raw))

    return full_chat_log

def hash_user_id(user_id):

    """ Convert input val (user id) into a hased value.

        Hash method: 
            1) Convert user_id int into string
            2) Hash the string
            3) Get positive value
            4) Covery value into an int
            5) Get only 10 first values
    
        Parameters
        ----------
        user_id : `str`
            User id to hash
    
        Returns
        -------
        user_id_hashed : `int`
            Hashed user id
    """

    return int(abs(hash(str(user_id))) / (10**10))

def get_timestamp(text_line):

    """ Extract timestamp from the current chat log text line.
    
        Parameters
        ----------
        text_line : `str`
            Single text line from the uploaded chat log
    
        Returns
        -------
        timestamp : `datetime.time`
            timestamp for the chat log text line.
    """

    # Expect HH:MM:SS
    chat_log_hour = text_line[0:2]
    chat_log_minute = text_line[3:5]
    chat_log_second = text_line[6:8]

    # If proper timestamp given -- 'normal' message, otherwise newline
    if chat_log_hour.isdigit() and chat_log_minute.isdigit() and chat_log_second.isdigit():
        # SANITIZE
        if (int(chat_log_hour) >= 0 and int(chat_log_hour) <= 23 and 
           int(chat_log_minute) >= 0 and int(chat_log_minute) <= 59 and
           int(chat_log_second) >= 0 and int(chat_log_second) <= 59):
            return time(int(chat_log_hour), int(chat_log_minute), int(chat_log_second))
        else:
            print('<p>Error. timestamp incorrect format</p>')
            exit()
    else:
        return None

def get_user_name(text_line):

    """ Extract username from the current chat log text line.
    
        Parameters
        ----------
        text_line : `str`
            Single text line from the uploaded chat log
    
        Returns
        -------
        username : `str`
            username that submitted the chat log text line.
    """

    user_name = text_line[9:text_line.find(':', 9)].strip()

    # Instance where chat log includes From Author:
    if user_name.find("From") == 0:
        user_name = user_name[len("From")+1:].strip()

    # Instance where private message
    if user_name.find("(Privately)") != -1:
        to_index = user_name.find(" to ")
        user_name = user_name[:to_index-1].strip()

    return user_name

def get_chat_message(text_line, raw_text=False):

    """ Extract chat message from the current chat log text line.
    
        Parameters
        ----------
        text_line : `str`
            Single text line from the uploaded chat log
        raw_text : `bool`
            True if extract ALL text (line consists of only message text), 
            False if extract partial text (line consists of message, timestamp, and username)
    
        Returns
        -------
        chat_message : `str`
            chat message from the chat log text line.
    """

    if raw_text:
        return text_line
    return text_line[text_line.find(':', 9)+2:]

def time_to_minutes(hours, minutes):

    """ Convert time from hours/minutes to total minutes.
    
        Parameters
        ----------
        hours : `int`
            Number of hours
        minutes : `int`
            Number of minutes
    
        Returns
        -------
        total_minutes : `int`
            total number of minutes from the total time.
    """

    return hours*60 + minutes

def name_to_id(name):

    """ Convert name to an id.

        Process: convert all spaces to underlines 
    
        Parameters
        ----------
        name : `str`
            Username to convert
    
        Returns
        -------
        name_id : `str`
            name id without spaces.
    """

    return name.replace(" ", "_").lower()

def sort_dict_by_key(data_dict, dict_key):

    """ Sort dictionary by a given key.
    
        Parameters
        ----------
        data_dict : `dict` [`str`, `str`]
            Dictionary to sort
        dict_key : `str`
            Dictionary key to sort by
    
        Returns
        -------
        data_dict_sorted : `dict` [`str`, `str`]
            Sorted dictionary
    """

    if len(data_dict) == 1:
        return data_dict

    # Natural sort by key
    convert = lambda text: int(text) if text.isdigit() else text.lower() 
    alphanum_key = lambda key: [ convert(c) for c in re.split('([0-9]+)', key) ] 
    sorted_list = sorted(data_dict.items(), key=lambda my_dict: alphanum_key(str(my_dict[1][dict_key])))

    # Generate sorted dict from sorted list
    sorted_dict = {}
    for x in sorted_list:
        sorted_dict[x[0]] = x[1]

    return sorted_dict

def get_user_mapping_dict(full_chat_log):

    """ Generate map for users (id to anonymous id).
    
        Parameters
        ----------
        full_chat_log : `list` [`ChatEntry`]
            List of all zoom chat log entries stored as ChatEntry objects.
    
        Returns
        -------
        users_map_by_id : `dict` [`str`, `str`]
            Dictionary with mapping between user id and anonymous user id
    """

    users_map_by_id = {}
    for curr_chat_entry in full_chat_log:

        chat_author = curr_chat_entry.author
        chat_author_anon = curr_chat_entry.anon_author_id

        # Already accounted this user
        if chat_author in users_map_by_id.keys():
            continue

        users_map_by_id[chat_author] = {
            'chat_author': chat_author,
            'chat_author_anon': chat_author_anon,
        }

    return users_map_by_id

def get_timestamp_diff(datetime1, datetime2):

    """ Calculate the difference between two datetime.time stamps.
    
        Parameters
        ----------
        datetime1 : `datetime.time`
            First time stamp

        datetime2 : `datetime.time`
            Second time stamp
    
        Returns
        -------
        diff : `datetime.timedelta` 
            Difference between the two timestamps
    """

    date_base = dt.date(1, 1, 1)
    time1 = dt.datetime.combine(date_base, datetime1)
    time2 = dt.datetime.combine(date_base, datetime2)
    diff = time2 - time1
    return diff

def addSecs(tm, secs):
    fulldate = dt.datetime(100, 1, 1, tm.hour, tm.minute, tm.second)
    fulldate = fulldate + dt.timedelta(seconds=secs)
    return fulldate.time()

##################################################
# CALCULATION/ANALYSIS FUNCTIONS #
##################################################

def calc_num_messages_by_user(full_chat_log):

    """ Calculate the number of messages submitted per unique user.
    
        Parameters
        ----------
        full_chat_log : `list` [`ChatEntry`]
            List of all zoom chat log entries stored as ChatEntry objects.
    
        Returns
        -------
        messages_by_user : `dict` [`str`, `str`]
            Dictionary of analysis results
    """

    messages_by_user = {}

    # Count number of messages from the current user
    for curr_chat_entry in full_chat_log:
        chat_author = curr_chat_entry.author

        # Initialize dict key:val for key author
        if chat_author not in messages_by_user:
            messages_by_user[chat_author] = {
                'chat_author' : chat_author,
                'num_messages' : 0,
                'first_msg_timestamp' : curr_chat_entry.timestamp,
                'last_msg_timestamp' : curr_chat_entry.timestamp,
            }
        messages_by_user[chat_author]['num_messages'] += 1

        if curr_chat_entry.timestamp < messages_by_user[chat_author]['first_msg_timestamp']:
            messages_by_user[chat_author]['first_msg_timestamp'] = curr_chat_entry.timestamp
        if curr_chat_entry.timestamp > messages_by_user[chat_author]['last_msg_timestamp']: 
            messages_by_user[chat_author]['last_msg_timestamp'] = curr_chat_entry.timestamp

    return messages_by_user

def calc_num_messages_by_minute(full_chat_log):

    """ Calculate the number of messages submitted per minute.
    
        Parameters
        ----------
        full_chat_log : `list` [`ChatEntry`]
            List of all zoom chat log entries stored as ChatEntry objects.
    
        Returns
        -------
        num_messages_by_min : `dict` [`str`, `str`]
            Dictionary of analysis results
    """

    first_timestamp = full_chat_log[0].timestamp
    last_timestamp = full_chat_log[-1].timestamp

    first_timestamp_minutes = time_to_minutes(first_timestamp.hour, first_timestamp.minute)
    last_timestamp_minutes = time_to_minutes(last_timestamp.hour, last_timestamp.minute)

    # Calculate the total duration (minutes) the chat log covers
    total_minutes = last_timestamp_minutes - first_timestamp_minutes

    num_messages_by_min = {}

    # Init dict of results
    for curr_minute in range(total_minutes+1):
        num_messages_by_min[curr_minute] = {
            'curr_minute' : curr_minute,
            'num_messages' : 0,
        }

    # Count number of messages by minute
    for curr_chat_entry in full_chat_log:
        chat_minutes = time_to_minutes(curr_chat_entry.timestamp.hour, 
                                       curr_chat_entry.timestamp.minute)
        chat_minutes_offset = chat_minutes - first_timestamp_minutes
        num_messages_by_min[chat_minutes_offset]['num_messages'] += 1

    return num_messages_by_min

def calc_num_messages_authors(full_chat_log):

    """ Calculate the number of unique messages by unique users.
    
        Parameters
        ----------
        full_chat_log : `list` [`ChatEntry`]
            List of all zoom chat log entries stored as ChatEntry objects.
    
        Returns
        -------
        total_data : `dict` [`str`, `str`]
            Dictionary of analysis results
    """

    total_authors = 0
    total_messages = 0
    total_participation_plus_three = 0
    messages_by_user = {}

    # Count number of messages from the current user
    for curr_chat_entry in full_chat_log:
        chat_author = curr_chat_entry.author
        if chat_author not in messages_by_user:
            total_authors += 1
            messages_by_user[chat_author] = {
                'num_messages' : 0,
                'per_messages' : 0,
            }
        messages_by_user[chat_author]['num_messages'] += 1
        total_messages += 1
        if messages_by_user[chat_author]['num_messages'] == 3:
            total_participation_plus_three += 1

    total_data = {
        'total_messages' : total_messages,
        'total_authors' : len(messages_by_user.keys()),
        'total_par_plus_three' : total_participation_plus_three
    }

    return total_data

def calc_polls(full_chat_log):

    """ Calculate which timestamps are poll responses.

    Parameters
    ----------
    full_chat_log : `list` [`ChatEntry`]
        List of all zoom chat log entries stored as ChatEntry objects.

    Returns
    -------
    polltimestamps : `list` [`datetime` HH:MM:SS]
        List of analysis results
    """

    polltimestamps = [] 
    rawtimestamps = []
    timestamps = []
    timecounts = []

    for chat in full_chat_log: 
        rawtimestamps.append(chat.timestamp)

    # dict of unique timestamps and frequency
    c = Counter(rawtimestamps)

    for val in c.values(): 
        timecounts.append(val)

    for time in c.keys():
        timestamps.append(time)

    # Calculate the rolling average of the frequencies
    rollingavg = []
    i = 0
    n = 3

    while i < len(timecounts) - (n + 1):
        this_window = timecounts[i : i + n]
        this_window_avg = sum(this_window) / n
        rollingavg.append(this_window_avg)
        i += 1

    # Calculate mean of the rolling average
    mean = 0
    for val in rollingavg:
        mean += val 
    mean = mean / len(rollingavg)

    # Select the index of poll timetamps based on the rolling averages above the mean
    pollindex = []
    for idx, v in enumerate(rollingavg):
        if(v >= 1.25 * mean):
            if(idx < len(rollingavg) - 5):
                pollindex.append(idx - 1)
                pollindex.append(idx)
                pollindex.append(idx + 1)
                pollindex.append(idx + 2)
                pollindex.append(idx + 3)
                pollindex.append(idx + 4)

    polltimestamps = []
    i = 0
    for k, v in c.items():
        if(i in pollindex):
            polltimestamps.append(k)
        i += 1

    return polltimestamps

def calc_poll_timestamps_per_minute(full_chat_log): 

    """ Calculate number of poll and non-poll messages per minute.
    
        Parameters
        ----------
        full_chat_log : `list` [`ChatEntry`]
            List of all zoom chat log entries stored as ChatEntry objects.
    
        Returns
        -------
        num_pollmessage_by_min : `dict` [`str`, `int`, `int`]
            Dictionary of analysis results
    """
    polltimestamps = calc_polls(full_chat_log)

    first_timestamp = full_chat_log[0].timestamp
    last_timestamp = full_chat_log[-1].timestamp

    first_timestamp_minutes = time_to_minutes(first_timestamp.hour, first_timestamp.minute)
    last_timestamp_minutes = time_to_minutes(last_timestamp.hour, last_timestamp.minute)

    # Calculate the total duration (minutes) the chat log covers
    total_minutes = last_timestamp_minutes - first_timestamp_minutes

    num_pollmessage_by_min = {}

    # Init dict of results
    for curr_minute in range(total_minutes+1):
        num_pollmessage_by_min[curr_minute] = {
            'curr_minute' : curr_minute,
            'num_poll' : 0,
            'num_non_poll' : 0,
        }

    # Count number of messages by minute
    for curr_chat_entry in full_chat_log:
        chat_second = curr_chat_entry.timestamp
        chat_minutes = time_to_minutes(curr_chat_entry.timestamp.hour, 
                                       curr_chat_entry.timestamp.minute)
        chat_minutes_offset = chat_minutes - first_timestamp_minutes
        if chat_second in polltimestamps:
            num_pollmessage_by_min[chat_minutes_offset]['num_poll'] += 1
        else:
            num_pollmessage_by_min[chat_minutes_offset]['num_non_poll'] += 1

    return num_pollmessage_by_min

def calc_num_participation_by_user(full_chat_log, messages_by_user):

    """ Calculate participation points and penalties for all users in all chatlogs
    
        Returns
        -------
        participation_by_user: `dict` [`str`, `int`, `int`, `datetime`,`datetime``timedelta`, `int`, ‘int]
    """
    full_points_val = 5
    spread_penalty_val = 0.30
    participation_by_user = {}

    start_stamp = list(full_chat_log)[0].timestamp
    end_stamp = list(full_chat_log)[-1].timestamp
    full_session_time = get_timestamp_diff(start_stamp, end_stamp)

    full_credit_num_msgs = int(full_points_val)
    spread_threshold = float(spread_penalty_val)

    for chat_author in messages_by_user.keys():
        first_stamp = messages_by_user[chat_author]['first_msg_timestamp']
        last_stamp = messages_by_user[chat_author]['last_msg_timestamp']

        if first_stamp == last_stamp:
            last_stamp = addSecs(last_stamp, 60)

        timedelta = get_timestamp_diff(first_stamp, last_stamp)
        
        points = messages_by_user[chat_author]['num_messages'] / full_credit_num_msgs
            
        if points >= 1:
            points = 1

        user_session_ratio = timedelta / full_session_time
        spread_penalty = user_session_ratio / spread_threshold

        if user_session_ratio >= spread_threshold: 
            final_score = points
            spread_penalty = 1
        elif user_session_ratio == 0:
            final_score = 0
            spread_penalty = 0
        else: 
            final_score = spread_penalty * points

        participation_by_user[chat_author] = {
            'chat_author' : chat_author,
            'num_messages' : messages_by_user[chat_author]['num_messages'],
            'num_points' : round(points, 1),
            'first_msg_timestamp' : messages_by_user[chat_author]['first_msg_timestamp'],
            'last_msg_timestamp' : messages_by_user[chat_author]['last_msg_timestamp'],
            'timedelta' : timedelta,
            'penalty' : round(spread_penalty, 1),
            'finalscore' : round(final_score, 1)
        }
    return participation_by_user 
def generate_chat_entries_by_user(full_chat_log):

    """ Calculate chat log entires by user.
    
        Parameters
        ----------
        full_chat_log : `list` [`ChatEntry`]
            List of all zoom chat log entries stored as ChatEntry objects.
    
        Returns
        -------
        chat_entries_by_user : `dict` [`str`, `str`]
            Dictionary of analysis results
    """

    chat_entries_by_user = {}

    # Count number of messages from the current user
    for curr_chat_entry in full_chat_log:
        chat_author = curr_chat_entry.author
        if chat_author not in chat_entries_by_user:
            chat_entries_by_user[chat_author] = {
                'chat_author' : chat_author,
                'chat_entries' : []
            }
        chat_entries_by_user[chat_author]['chat_entries'].append(curr_chat_entry)

    return chat_entries_by_user

##################################################
# WEBSITE FUNCTIONS #
##################################################

def write_csv_from_dict(chat_log_file, base_dir_path, data_id, data_header, analysis_data):

    chat_log_file_name = chat_log_file.name[:-4]
    output_file_name = f'{chat_log_file_name}{data_id}.csv'
    output_path = base_dir_path.joinpath(output_file_name)

    # Writing the output CSV file
    with open(output_path, 'w') as output_csv:
    
        # Creating a csv writer object
        writer = csv.writer(output_csv)

        # Writing the headers
        writer.writerow(data_header)

        # Writing all content to the CSV
        output_row = []
        for key in analysis_data.keys():
            output_row.append(analysis_data[key])
        writer.writerow(output_row)

def write_csv_from_dict_of_dict(chat_log_file, base_dir_path, data_id, data_header, analysis_data):

    chat_log_file_name = chat_log_file.name[:-4]
    output_file_name = f'{chat_log_file_name}{data_id}.csv'
    output_path = base_dir_path.joinpath(output_file_name)

    # Writing the output CSV file
    with open(output_path, 'w') as output_csv:
    
        # Creating a csv writer object
        writer = csv.writer(output_csv)

        # Writing the headers
        writer.writerow(data_header)

        # Writing all content to the CSV
        for user_id in analysis_data.keys():
            output_row = []
            for key in analysis_data[user_id].keys():
                output_row.append(analysis_data[user_id][key])

            writer.writerow(output_row)

def write_csv_messages_by_user_by_timestamp(chat_log_file, base_dir_path, data_id, data_header, analysis_data):

    chat_log_file_name = chat_log_file.name[:-4]
    output_file_name = f'{chat_log_file_name}_messages_by_user_by_timestamp.csv'
    output_path = base_dir_path.joinpath(output_file_name)

    # Write data output to a CSV file
    with open(output_path, 'w') as output_csv:

        # Creating a csv writer object
        writer = csv.writer(output_csv)

        # Writing the headers
        writer.writerow(data_header)

        for curr_user_key in analysis_data.keys():
            for curr_chat_entry in analysis_data[curr_user_key]['chat_entries']:
                data_output = [curr_chat_entry.author, curr_chat_entry.message, curr_chat_entry.timestamp]
                writer.writerow(data_output)

def write_txt_original_chat_log(chat_log_file, base_dir_path, chat_log_data):

    chat_log_file_name = chat_log_file.name[:-4]
    output_file_name = f'{chat_log_file_name}_chat_log_full.txt'
    output_path = base_dir_path.joinpath(output_file_name)

    # Write data output to a CSV file
    with open(output_path, 'w') as output_txt:

        for curr_chat_entry in chat_log_data:
            chat_log_string = curr_chat_entry.raw_chat_line

            output_txt.write(chat_log_string)
            output_txt.write('\n\n')

def get_chat_log_file():

    # Command line parser to read data
    parser = argparse.ArgumentParser(description='Script to run analysis on Zoom chat logs' + 
        'Required arguments: file.txt with the text generated from Zoom.' + 
        'Optional arguments: none.'
    )
    parser.add_argument(
        'input_chat_log',
        type=str,
        help='file.txt of Zoom chat log.'
    )

    # Get information from the command line
    input_args = parser.parse_args()
    chat_log_file = Path(input_args.input_chat_log)

    return chat_log_file

def get_basedir_path(chat_log_file):
    # Find chat log base name
    # Assumes input format: <school>_<class>_<term>_<timestamp_code>
    # Ex: UCR_CS10online_Sp2019_GMT20190101-12345

    char_index = -1
    for _ in range(3): 
        char_index = chat_log_file.name.find('_', char_index + 1)

    base_dir_name = chat_log_file.name[:char_index]
    print(chat_log_file.name)
    print(base_dir_name)
    base_dir_path = Path.cwd().joinpath(base_dir_name)

    return base_dir_path

def get_results_dir_path(chat_log_file):
    # Find chat log base name
    # Assumes input format: <school>_<class>_<term>_<timestamp_code>
    # Ex: UCR_CS10online_Sp2019_GMT20190101-12345

    # Get file name without extension
    extension_index = chat_log_file.name.find('.')
    file_name = chat_log_file.name[:extension_index]

    # Create folder to place results
    results_path = Path.cwd().joinpath(f'results/{file_name}')

    return results_path

def environment_setup(results_path):
    """ Cleanup user upload files
    
    Args:
        results_path (Path): Path to the upload file
    
    Returns:
        None
    
    Raises:
        None
    """

    try:
        results_path.mkdir(parents=True)
    except FileExistsError:
        pass

def run():

    # Randomized user ID
    unique_id = str(uuid.uuid4())

    # Input file provided by the user
    chat_log_file = get_chat_log_file()

    # Array to hold the full chat log, formatted without html)
    full_chat_log = read_chat_log_file(chat_log_file)

    # Create mapping for user to be anonymous
    users_mapping_by_id = get_user_mapping_dict(full_chat_log)

    # base_dir_path = get_basedir_path(chat_log_file)
    results_dir_path = get_results_dir_path(chat_log_file)
    environment_setup(results_dir_path)

    # Calculate number of messages by user
    num_messages_by_user = calc_num_messages_by_user(full_chat_log)
    num_messages_by_user = sort_dict_by_key(num_messages_by_user, 'chat_author')
    output_id = '_num_messages_by_user_analysis'
    output_header = ['username', 'num_messages', 'First message timestamp', 'Last message timestamp']
    write_csv_from_dict_of_dict(chat_log_file, results_dir_path, output_id, output_header, num_messages_by_user)

    # Calculate number of messages by minute
    num_messages_by_minute = calc_num_messages_by_minute(full_chat_log)
    num_messages_by_minute = sort_dict_by_key(num_messages_by_minute, 'curr_minute')
    output_id = '_num_messages_by_min_analysis'
    output_header = ['Minute', 'num_messages']
    write_csv_from_dict_of_dict(chat_log_file, results_dir_path, output_id, output_header, num_messages_by_minute)

     # Calculate number of polls by minute
    num_poll_messages_by_minute = calc_poll_timestamps_per_minute(full_chat_log)
    num_poll_messages_by_minute = sort_dict_by_key(num_poll_messages_by_minute, 'curr_minute')
    output_id = '_num_poll_msg_by_min_analysis'
    output_header = ['Minute', 'num_poll' 'num_non_poll']
    write_csv_from_dict_of_dict(chat_log_file, results_dir_path, output_id, output_header, num_poll_messages_by_minute)

    num_participation_points_by_user = calc_num_participation_by_user(full_chat_log, num_messages_by_user)
    num_participation_points_by_user = sort_dict_by_key(num_participation_points_by_user, 'chat_author')
    output_id = '_participation_points_by_user'
    output_header = ['Name', '# of Msgs', 'Message Score', 'First Timestamp', 'Last Timestamp', 'Time Spread', 'Penalty Multiplier', 'Final Score']
    write_csv_from_dict_of_dict(chat_log_file, results_dir_path, output_id, output_header, num_participation_points_by_user)

    # Calulate number of unique authors and messages
    total_messages_authors = calc_num_messages_authors(full_chat_log)
    output_id = '_metrics_analysis'
    output_header = ['# of messages', '# unique users', '# users participated >= 3 times']
    write_csv_from_dict(chat_log_file, results_dir_path, output_id, output_header, total_messages_authors)

    # Display message entries by author by timestamp
    chat_entries_by_user = generate_chat_entries_by_user(full_chat_log)
    chat_entries_by_user = sort_dict_by_key(chat_entries_by_user, 'chat_author')
    output_id = '_messages_by_user_by_timestamp'
    output_header = ['User', 'Message', 'Timestamp']
    write_csv_messages_by_user_by_timestamp(chat_log_file, results_dir_path, output_id, output_header, chat_entries_by_user)

    # Output the original uploaded chat log
    write_txt_original_chat_log(chat_log_file, results_dir_path, full_chat_log)

if __name__ == '__main__':
    run()
