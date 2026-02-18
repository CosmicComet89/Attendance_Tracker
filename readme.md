For creating a deployment package, follow the steps
1) Remove-Item -Recurse -Force lambda_package
2) Remove-Item lambda_deployment.zip
3) mkdir lambda_package
4) python -m pip install -r requirements.txt -t lambda_package
5) copy lambda_function.py lambda_package\
6) cd lambda_package
7) Compress-Archive -Path * -DestinationPath ..\lambda_deployment.zip
8) cd ..
