from flask import Flask, request, jsonify
import subprocess
import os
import json

app = Flask(__name__)

@app.route('/process', methods=['POST'])
def process_cv():
    """
    Expects JSON: {"job_dir": "/data/jobs/..."}
    """
    data = request.get_json()
    job_dir = data.get('job_dir')
    
    if not job_dir:
        return jsonify({'error': 'job_dir required'}), 400
    
    try:
        result = subprocess.run(
            ['python3', '-m', 'cv_processor.processor', '--job-dir', job_dir],
            capture_output=True,
            text=True,
            timeout=300
        )
        return jsonify({
            'status': 'success' if result.returncode == 0 else 'error',
            'stdout': result.stdout,
            'stderr': result.stderr,
            'returncode': result.returncode
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok'})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
