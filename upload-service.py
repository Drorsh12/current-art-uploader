import os
from datetime import datetime
import json
from functions import *

LOCAL_PACKAGES_FOLDER = os.getenv('LOCAL_PACKAGES_FOLDER', default='/artifactory-uploader/package/')
repo_to_scan = os.getenv('REPO_TO_SCAN', default='ggggggg-npm-upload-local')
repo_to_upload = os.getenv('REPO_TO_UPLOAD', default='ggggggg-npm-dev-local')
scan_and_upload_repo_group = os.getenv('REPO_GROUP', default='ggggggg-npm-dev-uploader-virtual')

log(
    0,
    'scan: ' + repo_to_scan +
    ' upload: ' + repo_to_upload +
    ' virtual: ' + scan_and_upload_repo_group
)

def artifactory_uploader():
    data = get_repo_data(repo_name=repo_to_scan, token=AUTH_TOKEN)
    pretty_data = json.dumps(data, indent=4)
    data_dict = json.loads(pretty_data)

    if data_dict:
        for item in data_dict['results']:
            log(0, 'Scanning item:' + item['name'])

            # construct the download url and registry url for the package
            filepath = item['path'] + "/" + item["name"]
            download_url = f"{BASE_URL}{repo_to_scan}/{filepath}"
            scan_and_upload_registry_url = f"{BASE_URL}api/npm/{scan_and_upload_repo_group}"

            # skip packages that are not tgz files (temporary, the get_repo_data should return only tgzs.)
            if ".tgz" not in download_url:
                continue

            # get the npm name and version from the extended properties of the item in the api response
            if item['properties'][0]['key'] == 'npm.name':
                npm_name = item['properties'][0]['value']
                npm_version = item['properties'][1]['value']
            else:
                npm_name = item['properties'][1]['value']
                npm_version = item['properties'][0]['value']

            # check if the package already exists in the repository. if yes, delete the package from the uploader repository and continue to the next package
            if check_package_existence(
                npm_name=npm_name,
                npm_version=npm_version,
                repo_name=repo_to_upload,
                token=AUTH_TOKEN
            ):
                delete_package(filepath, repo_to_scan, AUTH_TOKEN)
                continue

            # try to install the package using npm install, if fails, skip this package
            if not npm_install_successful(
                download_url=download_url,
                registry_url=scan_and_upload_registry_url
            ):
                continue

            # download the package using wget, if fails, skip this package
            if not download_package_successful(
                destination_path=LOCAL_PACKAGES_FOLDER,
                download_url=download_url
            ):
                continue

            # if download successful and package is valid, get the local path of the downloaded package and upload the package to the repository
            local_package_path = get_local_downloaded_package_realpath(
                packages_folder=LOCAL_PACKAGES_FOLDER
            )

            if upload_package(
                local_package_path=local_package_path,
                filepath=filepath,
                repo_name=repo_to_upload
            ):
                delete_package(filepath, repo_to_scan, AUTH_TOKEN)
    else:
        log(0, "No packages found in the repository.")

artifactory_uploader()
