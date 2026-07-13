#!/bin/bash

# Run the uploader-service.py script
echo "Output of uploader script"
python3 -u uploader-service.py

# Run the clean-libraries.py script
echo "Output of clean script"
python3 -u clean-libraries.py