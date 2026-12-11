FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
# Install from the pinned file rather than naming packages here, so the image runs the same
# Flask the tests ran against. Copied on its own first, so a change to app/ does not
# invalidate the dependency layer.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Apache-2.0 asks that the licence and the NOTICE travel with the work, and the image is a
# copy of the work that leaves this repository on its own: it is pushed to GHCR and pulled by
# people who never see the source tree. They were left behind, and *.md in .dockerignore meant
# no amount of COPY . would have brought them either.
COPY LICENSE NOTICE ./
COPY app ./app
RUN useradd --create-home appuser
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/api/health')" || exit 1
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "4", "app.server:create_app()"]
