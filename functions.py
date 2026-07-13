#!/usr/bin/python3

import requests
import os
from datetime import datetime
import subprocess
import tarfile
import json

DEBUG = os.getenv('DEBUG', default='false')
AUTH_TOKEN = os.getenv('AUTH_TOKEN')
PUSHGATEWAY_URL = os.getenv('PUSHGATEWAY_URL')
Loglevel = ["[DEBUG: ", "[INFO: ", "[WARN: ", "[ERROR: "]
BASE_URL = os.getenv('BASE_URL', default='https://artifactory.aaa.iii/artifactory/')
METRIC_NAME = os.getenv('METRIC_NAME', default='infra_job')
# CERT = os.environ.get('REQUESTS_CA_BUNDLE', 'DEV-CA01.cer')
CERT_PATH = '/etc/ssl/certs/ca-bundle.crt'

# Log function with levels: [0-DEBUG], [1-INFO], [2-WARN], [3-ERROR]
def log(loglevel, message):

    date = datetime.now().strftime("%d/%m/%y %H:%M:%S ")
    if loglevel:
        print(date + Loglevel[loglevel] + message)
    else:
        if DEBUG == "true":
            print(date + Loglevel[loglevel] + message)

def check_package_existence(npm_name, npm_version, repo_name, token):
    URL = BASE_URL + "api/search/aql"
    headers = {'Authorization': f'Bearer {token}','content-type': 'text/plain'}
    # Query by npm name/version so upload decisions are idempotent per package version.
    data = 'items.find({"repo":' +"\"" + repo_name + "\"}," + "{\"@npm.name\":" + "\"" + npm_name + "\"}," + "{\"@npm.version\":" + "\"" + npm_version + "\"})"
    response = requests.post(
        URL,
        data=data,
        headers=headers,
        verify=CERT_PATH
)
    if len((response.json())["results"]) != 0:
        log(
            1,
            f"The package {npm_name}-{npm_version} exists in {repo_name} repository."
        )
        return 1
    else:
        log(
            1,
            f"The package {npm_name}-{npm_version} does not exist in {repo_name} repository!"
        )
        return 0
# this function requires .npmrc configured with the auth token for the repository
def upload_package(local_package_path, filepath, repo_name):
    registry_url = f"{BASE_URL}api/npm/{repo_name}"

    try:
        # Fast auth pre-check so publish failures are clearer in logs.
        whoami_command = f"npm whoami --registry={registry_url} --loglevel=error"
        subprocess.run(whoami_command, check=True, shell=True)
    except Exception as e:
        log(3, f"Failed to authenticate with {repo_name} repository! check.npmrc file")
        return 0

    try:
        publish_command = f"npm publish --registry={registry_url} {local_package_path} --loglevel=error"
        subprocess.run(publish_command, check=True, shell=True)
        log(1, f"The package {filepath} in {repo_name} repository was uploaded successfully.")
    except Exception as e:
        log(3, f"Failed to publish the package {filepath} package to {repo_name} repository!")
        return 0

    return 1


def delete_package(filepath, repo_name, token):
    url_params = f"{repo_name}/{filepath}"
    URL = BASE_URL + url_params
    headers = {
        'Authorization': f'Bearer {token}',
        'content-type': 'text/plain'
    }

    response = requests.delete(URL, headers=headers, verify=CERT_PATH)

    if response.status_code == 204:
        log(1, f"The package {filepath} in {repo_name} repository was deleted successfully.")
        return 1
    else:
        log(3, f"Failed to delete {filepath} package from {repo_name} repository! Status code: [{response.status_code}]")
        return 0


def get_repo_data(repo_name, token):
    URL = BASE_URL + "api/search/aql"
    headers = {
        'Authorization': f'Bearer {token}',
        'content-type': 'text/plain'
    }

    data = (
        # Only fields required by uploader/cleaner flow are included.
        'items.find({"repo" : "' + repo_name +
        '"}).include("@npm.name","@npm.version")'
    )

    response = requests.post(URL, data=data, headers=headers, verify=CERT_PATH)
    json_response = response.json()

    if len(json_response['results']) == 0:
        return 0
    else:
        return json_response
def send_metric(gateway_url, status):
    headers = {
        'X-Requested-With': 'Python requests',
        'content-type': 'text/xml'
    }
    data = METRIC_NAME + "{} " + str(status) + "\n"
    url = gateway_url + "/metrics/job/artifactory-uploader"

    try:
        r = requests.post(url, headers=headers, data=data, verify=CERT_PATH)
    except Exception as e:
        print(e)


def npm_install_successful(download_url, registry_url):
    # Dry-run install validates dependency resolution without mutating node_modules.
    npm_install_command = (
        f"npm install {download_url} --registry {registry_url} "
        "--legacy-peer-deps --omit=optional --ignore-scripts "
        "--omit=dev --dry-run --loglevel=error"
    )

    try:
        subprocess.run(npm_install_command, check=True, shell=True)
    except Exception as e:
        print(e)
        log(3, 'The package ' + download_url + ' failed the npm installation test')
        return False

    log(1, 'The package ' + download_url + ' passed the npm installation test')
    return True


def download_package_successful(destination_path, download_url):
    try:
        # Keep a single package tarball in the staging directory to simplify upload path resolution.
        remove_previous_package_command = f"rm -rf {destination_path}/*.tgz"
        subprocess.run(remove_previous_package_command, check=True, shell=True)

        # download the package to the destination path
        download_command = (
            f"wget -q -P {destination_path} {download_url} "
            "--no-check-certificate"
        )
        subprocess.run(download_command, check=True, shell=True)

    except Exception as e:
        log(3, 'Failed downloading ' + download_url + ' package')
        print(e)
        return False

    return True


# this function assumes the package is the only tgz file in the destination path
def get_local_downloaded_package_realpath(packages_folder):
    local_package_path = os.popen(
        f"realpath {packages_folder}*.tgz"
    ).read()  # must upload ONLY tgz files!

    local_package_path = local_package_path[:-1]  # remove the trailing newline
    return local_package_path


def read_package_json_from_tgz(local_package_path):
    try:
        with tarfile.open(local_package_path, "r:gz") as tar:
            # npm pack archives store package metadata under package/package.json.
            package_json_member = tar.getmember("package/package.json")
            package_json_file = tar.extractfile(package_json_member)
            if not package_json_file:
                return None

            package_json_bytes = package_json_file.read()
            package_json_text = package_json_bytes.decode("utf-8")
            return json.loads(package_json_text)
    except Exception as e:
        log(3, f"Failed reading package.json from {local_package_path}")
        print(e)
        return None


def _normalize_os_field(os_field):
    if isinstance(os_field, str):
        return [os_field.lower()]
    if isinstance(os_field, list):
        return [str(item).lower() for item in os_field]
    return []


def is_linux_incompatible_package(npm_name, package_json):
    # Name-based heuristic catches common platform-specific package naming conventions.
    lowered_name = str(npm_name).lower()
    windows_markers = ["win32", "windows", "win64", "win"]
    if any(marker in lowered_name for marker in windows_markers):
        return True

    if not package_json or "os" not in package_json:
        return False

    os_values = _normalize_os_field(package_json.get("os"))
    if not os_values:
        return False

    # npm "os" entries can be allow-list values (linux/win32) or deny-list values (!linux).
    positive_values = [value for value in os_values if not value.startswith("!")]
    negative_values = [value[1:] for value in os_values if value.startswith("!")]

    if "linux" in negative_values:
        return True

    if "win32" in positive_values or "windows" in positive_values:
        return True

    if positive_values and "linux" not in positive_values:
        return True

    return False


def npm_pack_successful(download_url, registry_url):
    # Fallback validation for packages that are intentionally not installable on linux.
    npm_pack_command = (
        f"npm pack {download_url} --registry {registry_url} --loglevel=error"
    )

    try:
        subprocess.run(npm_pack_command, check=True, shell=True)
    except Exception as e:
        print(e)
        log(3, 'The package ' + download_url + ' failed the npm pack test')
        return False

    log(1, 'The package ' + download_url + ' passed the npm pack test')
    return True