import http.client
import json
import os
import subprocess
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

import psutil


def request(host, path, *, payload=None, local=False):
    if not local:
        if host not in {"en.wikipedia.org", "pypi.org"}:
            raise ValueError("Unapproved network destination")
        class NoRedirect(HTTPRedirectHandler):
            def redirect_request(self, *args):
                return None
        url = Request("https://" + host + path, headers={"User-Agent": "Project-Nolan/0.1"})
        with build_opener(NoRedirect).open(url, timeout=8) as response:
            data = response.read(1048577)
        if len(data) > 1048576:
            raise ValueError("Provider response too large")
        return json.loads(data)
    connection = http.client.HTTPConnection("127.0.0.1", 11434, timeout=30)
    try:
        body = json.dumps(payload).encode() if payload is not None else None
        connection.request("POST" if body else "GET", path, body, {
            "User-Agent": "Project-Nolan/0.1", "Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f"Provider returned HTTP {response.status}")
        data = response.read(1048577)
        if len(data) > 1048576:
            raise ValueError("Provider response too large")
        return json.loads(data)
    finally:
        connection.close()


def chat(prompt, model, history=()):
    data = request(None, "/api/chat", local=True, payload={
        "model": model, "stream": False, "messages": [*history, {"role": "user", "content": prompt}]})
    return data["message"]["content"]


def web(query):
    data = request("en.wikipedia.org", "/w/api.php?" + urlencode({
        "action": "opensearch", "format": "json", "limit": 5, "search": query}))
    return "\n".join(f"{name} — {url}" for name, url in zip(data[1], data[3])) or "No Wikipedia results."


def metrics():
    cpu = psutil.cpu_percent(interval=.2)
    ram = psutil.virtual_memory().percent
    disk = psutil.disk_usage(str(Path.home())).percent
    return (f"CPU {cpu}% over 0.2 seconds | RAM {ram}% | disk {disk}% used. "
            + ("High utilization warrants a closer look." if max(cpu, ram, disk) >= 90
               else "This sample shows no utilization above 90%."))


def document(path):
    if path.stat().st_size > 8_000_000:
        raise ValueError("File exceeds 8 MB")
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(path)
        return "\n".join((page.extract_text() or "")[:8000] for page in reader.pages[:4])[:16000]
    if path.suffix.lower() not in {".txt", ".md", ".csv"}:
        raise ValueError("Use UTF-8 text, Markdown, CSV or PDF")
    with path.open(encoding="utf-8-sig") as stream:
        return stream.read(16000)


def summarize(text):
    """Select representative sentences in source order from the extracted passage."""
    import re
    from collections import Counter
    sentences = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    words = [re.findall(r"\b[a-z]{4,}\b", sentence.lower()) for sentence in sentences]
    counts = Counter(w for group in words for w in set(group))
    best = sorted(range(len(sentences)), key=lambda i: -sum(counts[w] for w in set(words[i])) /
                  max(1, len(words[i])))[:3]
    return " ".join(sentences[i] for i in sorted(best))[:1200]


def package(name):
    data = request("pypi.org", f"/pypi/{name}/json")
    info = data["info"]
    return f"{info['name']} {info['version']} — {info['summary']}\nhttps://pypi.org/project/{name}/"
