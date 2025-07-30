# Full-stack development image extending DockaShell base
FROM dockashell/default-dev:latest

# Switch to root for installation
USER root

# Install development tools
RUN apt-get update && apt-get install -y \
    # Node.js, npm, and Python are already in base image
    postgresql-client \
    libpq-dev \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install global npm packages
RUN npm install -g \
    create-react-app \
    typescript \
    eslint \
    prettier \
    jest \
    @testing-library/react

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