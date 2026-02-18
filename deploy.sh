#!/bin/bash

# Script to package and deploy Lambda function

echo "Creating deployment package..."

# Create a directory for the deployment package
mkdir -p lambda_package
cd lambda_package

# Install dependencies
pip install -r ../requirements.txt -t . --break-system-packages

# Copy the Lambda function
cp ../lambda_function.py .

# Create zip file
zip -r ../lambda_deployment.zip .

cd ..

echo "Deployment package created: lambda_deployment.zip"
echo "Size: $(du -h lambda_deployment.zip | cut -f1)"
