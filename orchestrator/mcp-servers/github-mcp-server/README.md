# GitHub MCP Server Setup

This directory contains the configuration for running the GitHub MCP Server, which provides AI agents with access to GitHub functionality.

## Setup Instructions

1. Create a `.env` file in this directory with the following content:
   ```env
   GITHUB_PERSONAL_ACCESS_TOKEN=your_github_token_here
   ```

2. Create a GitHub Personal Access Token:
   - Go to GitHub Settings > Developer Settings > Personal Access Tokens
   - Create a new token with the following scopes:
     - `repo` (Full control of private repositories)
     - `workflow` (Update GitHub Action workflows)
     - `read:packages` (Read packages from GitHub Package Registry)

3. Start the server:
   ```bash
   docker-compose up -d
   ```

4. The server will be available at `http://localhost:3000`

## Available Tools

The GitHub MCP Server provides various tools for:
- Repository management
- Code search and analysis
- Pull request and issue management
- Security scanning
- And more

For full documentation of available tools, see: https://github.com/github/github-mcp-server

## Configuration Options

The server is configured to use all available toolsets by default. You can modify the `docker-compose.yml` file to:
- Enable read-only mode
- Change the port
- Adjust other settings

## Security Note

Never commit your `.env` file or expose your GitHub token. The `.env` file is automatically gitignored for security.