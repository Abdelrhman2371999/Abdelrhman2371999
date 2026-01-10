#!/usr/bin/env python3
"""
Automated stats updater for GitHub Profile
"""
import requests
from datetime import datetime

def update_readme():
    # Fetch your latest repository data
    api_url = "https://api.github.com/users/Abdelrhman2371999/repos"
    response = requests.get(api_url)
    repos = response.json()
    
    # Generate dynamic content
    latest_projects = "\n".join([f"- **{repo['name']}**: {repo['description'] or 'No description'}" 
                                for repo in repos[:3]])
    
    # Update README
    with open('README.md', 'r') as file:
        content = file.read()
    
    # Replace dynamic section
    updated = content.replace("<!--DYNAMIC_CONTENT-->", 
                             f"**Last Updated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n{latest_projects}")
    
    with open('README.md', 'w') as file:
        file.write(updated)

if __name__ == "__main__":
    update_readme()
