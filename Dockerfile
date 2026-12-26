ARG WEB_IMAGE=nginx:alpine
FROM ${WEB_IMAGE}
COPY nginx.conf /etc/nginx/nginx.conf
COPY index.html /srv/ns/index.html
COPY 焕新工位.html /srv/ns/studio/index.html
COPY 抽纸盒定制.html /srv/ns/paper/index.html
RUN gzip -k -6 /srv/ns/index.html /srv/ns/studio/index.html /srv/ns/paper/index.html
USER 101:101
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=4s --start-period=5s --retries=3 CMD wget -q -O - http://127.0.0.1:8080/healthz | grep -qx ok
ENTRYPOINT ["nginx","-g","daemon off;"]
