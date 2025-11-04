import socketserver
import json
import threading
import os

HOST, PORT = '127.0.0.1', 8009
DATA_FILE = 'tasks_db.json'

class ThreadedTCPRequestHandler(socketserver.BaseRequestHandler):
    """
    Handles a single client connection on its own thread.
    """
    
    def handle(self):
        print(f"CONNECTED: New client from {self.client_address[0]}")
        try:
            # 1. Receive data from the client
            request_bytes = self.request.recv(4096).strip()
            if not request_bytes:
                return 

            # 2. Parse the JSON command
            command = json.loads(request_bytes.decode('utf-8'))
            print(f"RECEIVED from {self.client_address[0]}: {command}")
            
            # 3. Get the required 'user' and 'action'
            user = command.get('user')
            action = command.get('action')

            if not user:
                response = {'status': 'ERROR', 'message': 'No user provided in request.'}
            else:
                # 4. Safely process the command
                response = self.process_command(user, action, command)

        except Exception as e:
            print(f"ERROR: {e}")
            response = {'status': 'ERROR', 'message': str(e)}
        
        # 5. Send the JSON response back to the client
        self.request.sendall(json.dumps(response).encode('utf-8'))
        print(f"DISCONNECTED: Client {self.client_address[0]}")

    def process_command(self, user, action, command_data):
        """
        Processes the command by safely modifying the shared data.
        """
        # Acquire the lock to ensure only one thread modifies the data at a time
        # This is a key CN concept: Thread Synchronization
        with self.server.lock:
            # --- CRITICAL SECTION START ---
            
            # Ensure the user has a task list in our database
            if user not in self.server.data:
                self.server.data[user] = {'tasks': {}, 'next_id': 1}

            user_data = self.server.data[user]
            response = {'status': 'SUCCESS'}

            try:
                if action == 'RETRIEVE':
                    # Return tasks as a list, sorted by ID
                    response['data'] = sorted(user_data['tasks'].values(), key=lambda t: t['id'])
                
                elif action == 'ADD':
                    task_id = user_data['next_id']
                    new_task = {
                        'id': task_id,
                        'task': command_data['task'],
                        'completed': False
                    }
                    user_data['tasks'][str(task_id)] = new_task
                    user_data['next_id'] += 1
                    response['message'] = f"Task {task_id} added."

                elif action == 'DELETE':
                    task_id_str = str(command_data['id'])
                    if task_id_str in user_data['tasks']:
                        del user_data['tasks'][task_id_str]
                        response['message'] = f"Task {task_id_str} deleted."
                    else:
                        response = {'status': 'ERROR', 'message': 'Task ID not found.'}
                
                elif action == 'TOGGLE':
                    task_id_str = str(command_data['id'])
                    if task_id_str in user_data['tasks']:
                        task = user_data['tasks'][task_id_str]
                        task['completed'] = not task['completed']
                        response['message'] = f"Task {task_id_str} toggled."
                    else:
                        response = {'status': 'ERROR', 'message': 'Task ID not found.'}
                
                else:
                    response = {'status': 'ERROR', 'message': 'Unknown action.'}

                # After any change, save the entire database
                self.server.save_data()
            
            except Exception as e:
                response = {'status': 'ERROR', 'message': f"Server-side error: {e}"}

            # --- CRITICAL SECTION END ---
            
            return response

class ConcurrentTCPServer(socketserver.ThreadingTCPServer):
    """
    A custom server class that holds the shared data and the lock.
    """
    # THIS IS THE FIX: It tells the OS to reuse the port address
    allow_reuse_address = True  

    def __init__(self, server_address, RequestHandlerClass):
        super().__init__(server_address, RequestHandlerClass)
        self.lock = threading.Lock() # The all-important lock
        self.data = self.load_data() # Load data on start

    def load_data(self):
        # Load the entire user database from a file
        with self.lock: # Also lock when loading
            if not os.path.exists(DATA_FILE):
                return {} # Return empty data if no file
            try:
                with open(DATA_FILE, 'r') as f:
                    return json.load(f)
            except json.JSONDecodeError:
                return {} # File is corrupt, start fresh

    def save_data(self):
        # Save the entire user database to a file
        # Note: This is called *inside* a 'with self.server.lock' block,
        # so we don't need to acquire the lock again here.
        try:
            with open(DATA_FILE, 'w') as f:
                json.dump(self.data, f, indent=4)
        except Exception as e:
            print(f"CRITICAL ERROR: Failed to save data: {e}")


if __name__ == "__main__":
    print(f"Starting Concurrent TCP Server on {HOST}:{PORT}")
    print(f"Data will be saved to {DATA_FILE}")
    print("Ready to receive client connections...")
    
    # Create the server, binding to localhost on port 8009
    with ConcurrentTCPServer((HOST, PORT), ThreadedTCPRequestHandler) as server:
        # Activate the server; it will run forever until you
        # interrupt the program with Ctrl-C
        server.serve_forever()