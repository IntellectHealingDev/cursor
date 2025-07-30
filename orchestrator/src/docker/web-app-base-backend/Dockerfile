# Backend development image extending DockaShell base
FROM dockashell/default-dev:latest

# Switch to root for installation
USER root

# Install backend development tools
RUN apt-get update && apt-get install -y \
    # Python is already in base image
    postgresql-client \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install Python packages
RUN pip install --no-cache-dir \
    fastapi \
    uvicorn[standard] \
    sqlalchemy \
    alembic \
    psycopg2-binary \
    pytest \
    pytest-asyncio \
    pytest-cov \
    httpx

# Switch back to non-root user
USER vscode

# Set working directory
WORKDIR /workspace

# Default command
CMD ["bash"] 