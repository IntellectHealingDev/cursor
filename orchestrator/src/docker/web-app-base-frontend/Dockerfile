# Frontend development image extending DockaShell base
FROM dockashell/default-dev:latest

# Switch to root for installation
USER root

# Install frontend development tools
RUN apt-get update && apt-get install -y \
    # Node.js and npm are already in base image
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

# Switch back to non-root user
USER vscode

# Set working directory
WORKDIR /workspace

# Default command
CMD ["bash"] 