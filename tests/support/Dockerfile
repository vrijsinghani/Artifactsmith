# Test-only fake Chat Completions endpoint. Not used by the shipped image.
# python:3.14-slim-trixie
FROM python:3.15-slim-trixie@sha256:b70a7fb3e60ceaf202ec9643be7d05cfddd334840ec58c54cda64242d743e41d
WORKDIR /app
COPY tests/support/fake_chat_llm.py /app/fake_chat_llm.py
RUN pip install --no-cache-dir "starlette==0.46.2" "uvicorn==0.34.2"
EXPOSE 8080
CMD ["python", "/app/fake_chat_llm.py"]
