FROM python:3.13-alpine
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir . && adduser -D -u 1000 guide && mkdir /data && chown guide /data
USER guide
ENV XMLTV_GUIDE_CONFIG=/data/config.json
VOLUME /data
EXPOSE 8077
CMD ["xmltv-guide", "serve"]
