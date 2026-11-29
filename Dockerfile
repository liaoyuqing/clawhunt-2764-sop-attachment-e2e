# Contract stub image used for both stand-in services (S3-SOP and S2-IAM).
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY mock_sop_iam ./mock_sop_iam
COPY tests/fixtures/gift-package-200k.jpg ./tests/fixtures/gift-package-200k.jpg

ENV MOCK_ALLOW_SEED=1 \
    DATABASE_URL=sqlite:////data/sop_iam.db \
    PYTHONUTF8=1
EXPOSE 8000
CMD ["python", "-m", "mock_sop_iam"]
