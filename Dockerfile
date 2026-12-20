FROM postgres:18-trixie

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates python3 python3-venv \
    && rm -rf /var/lib/apt/lists/* \
    && python3 -m venv /opt/hspace
ENV PATH="/opt/hspace/bin:$PATH" PYTHONPATH="/app/src" PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt requirements-cloud.txt ./
RUN pip install --no-cache-dir -r requirements-cloud.txt
COPY src/ src/
USER postgres
ENTRYPOINT ["python", "-m", "limousine.cloud"]
CMD ["serve"]
