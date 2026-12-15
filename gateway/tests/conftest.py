"""Run automated tests without importing deployment secrets from gateway/.env."""

import os

os.environ["PYTHON_DOTENV_DISABLED"] = "1"
