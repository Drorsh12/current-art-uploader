import os
import json
import subprocess
import re
from functions import *

# Environment variables
repo_to_scan = os.getenv('REPO_TO_SCAN', default='ggggggg-npm-upload-local')
repo_to_upload = os.getenv('REPO_TO_UPLOAD', default='ggggggg-npm-dev-local')
scan_and_upload_repo_group = os.getenv('REPO_GROUP', default='ggggggg-npm-dev-uploader-virtual')
push_gateway_url = os.getenv('PUSHGATEWAY_URL', default='https://pushgateway-infra.aaa.iiii')

def scan_repo(token):
    data = get_repo_data(repo_to_scan, token)
    pretty_data = json.dumps(data, indent=4)
    data_dict = json.loads(pretty_data)

    if data_dict:
        for item in data_dict['results']:
            filepath = item["path"] + "/" + item["name"]

            # package exists in npm local
            delete_package(filepath, repo_to_scan, token)

scan_repo("")