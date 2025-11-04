import socket
import json
from flask import Flask, render_template, request, redirect, url_for, session, flash

# --- CN Configuration (MUST MATCH YOUR SERVER'S CONFIGURATION) ---
SERVER_HOST = '127.0.0.1' 
SERVER_PORT = 8009

app = Flask(__name__)
# A 'secret_key' is required to use Flask sessions
app.secret_key = 'your_very_secret_key_change_this' 

def send_to_server(command):
    """
    Handles the network communication: connects to the server, 
    sends the JSON command, and returns the server's response.
    
    THIS IS THE CORE CN CLIENT CONCEPT.
    """
    try:
        # Create a socket connection
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client_socket:
            client_socket.connect((SERVER_HOST, SERVER_PORT))
            
            # Send the command as JSON
            command_json = json.dumps(command)
            client_socket.sendall(command_json.encode('utf-8'))
            
            # Receive the response
            response_bytes = client_socket.recv(4096)
            if response_bytes:
                response = json.loads(response_bytes.decode('utf-8'))
                return response
            else:
                return {'status': 'ERROR', 'message': 'Empty response from server.'}
            
    except ConnectionRefusedError:
        return {'status': 'ERROR', 'message': 'Connection refused. Is the TCP server running?'}
    except Exception as e:
        return {'status': 'ERROR', 'message': f'A network error occurred: {e}'}

@app.route('/')
def index():
    """Route to display the current To-Do list."""
    
    # Check if the user is "logged in" (i.e., has a username in their session)
    if 'username' not in session:
        return redirect(url_for('login'))

    username = session['username']
    
    # 1. Prepare the RETRIEVE command, now with the user's name
    command = {'action': 'RETRIEVE', 'user': username}
    
    # 2. Send command and get response
    response = send_to_server(command)
    
    # 3. Process the response
    if response.get('status') == 'SUCCESS':
        todo_list = response.get('data', [])
        message = None
    else:
        todo_list = []
        message = response.get('message', 'Failed to retrieve list from server.')
        
    return render_template('index.html', todo_list=todo_list, message=message, username=username)

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Route for the user to "log in" by providing a username."""
    if request.method == 'POST':
        username = request.form.get('username')
        if username:
            session['username'] = username # Store the username in the session
            return redirect(url_for('index'))
    return render_template('login.html')

@app.route('/logout')
def logout():
    """Route to clear the session and "log out" the user."""
    session.pop('username', None)
    return redirect(url_for('login'))

@app.route('/add', methods=['POST'])
def add_task():
    if 'username' not in session:
        return redirect(url_for('login'))

    task = request.form.get('task')
    if task:
        # Prepare the ADD command *with the username*
        command = {
            'action': 'ADD', 
            'task': task, 
            'user': session['username']
        }
        send_to_server(command)
        
    return redirect(url_for('index'))

@app.route('/delete/<int:task_id>', methods=['POST'])
def delete_task(task_id):
    if 'username' not in session:
        return redirect(url_for('login'))

    # Prepare the DELETE command *with the username*
    command = {
        'action': 'DELETE', 
        'id': task_id, 
        'user': session['username']
    }
    send_to_server(command)
    return redirect(url_for('index'))

@app.route('/toggle/<int:task_id>', methods=['POST'])
def toggle_task(task_id):
    if 'username' not in session:
        return redirect(url_for('login'))

    # Prepare the TOGGLE command *with the username*
    command = {
        'action': 'TOGGLE', 
        'id': task_id, 
        'user': session['username']
    }
    send_to_server(command)
    return redirect(url_for('index'))

if __name__ == '__main__':
    # Flask runs on its own port (5000)
    print("Starting Flask client on http://127.0.0.1:5000")
    print("Ensure your TCP server ('server.py') is running first!")
    app.run(debug=True, port=5000)