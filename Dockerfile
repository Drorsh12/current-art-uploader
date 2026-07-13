FROM artifactory.aaa.iii/gggggg-docker-dev/ofek-ubi8:8.2

USER root

ENV VM_OPTS="-Dfile.encoding=UTF-8 -Dsun.jnu.encoding=UTF-8"
ENV TZ=Asia/Jerusalem
ENV YUM_URL=http://yum.mmmmm.iii/repo/configurations/rhel8.x86_64.latest.repo
ENV APP_NAME=artifactory-uploader
ENV APP_DIR=/${APP_NAME}
ENV REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-bundle.crt

WORKDIR ${APP_DIR}

# removing RPM package of an older version of 'requests' [RPM -> PIP]
#RUN yum remove python3-requests

RUN dnf -y --config=${YUM_URL} module install nodejs:16 --disablerepo=* --enablerepo=BaseOS,AppStream && \
    dnf --best install -y --config=${YUM_URL} python3-pip.noarch git wget npm --disablerepo=* --enablerepo=BaseOS,AppStream && \
    /usr/bin/pip3 install -i https://artifactory.aaa.iii/artifactory/api/pypi/gggggg-pypi-dev-virtual/simple \
        --trusted-host artifactory.aaa.iii requests && \
    rm -rf /var/cache/yum && \
    update-ca-trust

COPY functions.py upload-service.py clean-libraries.py run_scripts.sh ./

RUN chmod -R a+rwx /artifactory-uploader/ && \
    mkdir /.npm && \
    chown -R 1000:0 "/.npm" && \
    chmod 777 -R "/.npm"

RUN npm --version

RUN node --version

USER worker

CMD ["sh", "run_scripts.sh"]
