import os
import json
from functions import *
from datetime import datetime, timedelta

# Environment variables
repo_to_scan = os.getenv('REPO_TO_SCAN', default='gggggggg-npm-upload-local')
repo_to_upload = os.getenv('REPO_TO_UPLOAD', default='gggggggg-npm-dev-local')
scan_and_upload_repo_group = os.getenv(
    'REPO_GROUP',
    default='gggggggg-npm-dev-uploader-virtual'
)
push_gateway_url = os.getenv(
    'PUSHGATEWAY_URL',
    default='https://pushgateway-infra.aaa.iii'  # Blurry in image
)

log(
    0,
    'scan: ' + repo_to_scan +
    ' upload: ' + repo_to_upload +
    ' virtual: ' + scan_and_upload_repo_group
)


def scan_repo(token):
    # Cleanup job scans the upload repo and removes stale artifacts.
    data = get_repo_data(repo_to_scan, token)
    pretty_data = json.dumps(data, indent=4)
    data_dict = json.loads(pretty_data)

    if data_dict:
        for item in data_dict['results']:

            if item['properties'][0]['key'] == "npm.name":
                npm_name = item['properties'][0]['value']
                npm_version = item['properties'][1]['value']
            else:
                npm_name = item['properties'][1]['value']
                npm_version = item['properties'][0]['value']

            filepath = item['path'] + "/" + item['name']
            lastModified = item['updated'].split(".")[0]

            # Convert the timestamp string to a datetime object
            datetime_object = datetime.strptime(
                lastModified,
                "%Y-%m-%dT%H:%M:%S"
            )

            # Calculate the date 1 day ago
            one_days_ago = datetime.now() - timedelta(days=1)

            # Check if the timestamp is older than 1 day
            if datetime_object < one_days_ago:
                print(
                    "The library " + filepath +
                    " is older than 1 days since last upload, start delete it...."
                )

                result = delete_package(filepath, repo_to_scan, token)

                if result:
                    print("Success to delete library: " + filepath)
                else:
                    print("Error to delete library: " + filepath)


log(1, 'Starting Artifactory Uploader cleaner...')

try:
    # Uses shared AUTH_TOKEN from functions.py environment loading.
    scan_repo(AUTH_TOKEN)
except Exception as e:
    log(3, 'Artifactory Uploader cleaner has ran into an error :()')
    print(e)
    # sendMetric(pushGatewayUrl, 1)
    quit()
