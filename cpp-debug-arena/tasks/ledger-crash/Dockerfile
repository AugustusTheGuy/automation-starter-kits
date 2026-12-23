# The agent works in /app. tests/ and solution/ are mounted only for grading.
FROM gcc:14
RUN apt-get update && apt-get install -y --no-install-recommends gdb python3 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY environment/ /app/
