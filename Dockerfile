FROM python:3.12-slim
WORKDIR /app
COPY backend/ backend/
COPY public/ public/
RUN useradd --create-home aria && mkdir /data && chown aria:aria /data
USER aria
ENV ARIA_DB=/data/aria.sqlite ARIA_FRAMES=/data/frames
EXPOSE 8000
# Local engine binds to loopback. Use host networking on Linux or run directly.
CMD ["python","backend/engine.py"]
