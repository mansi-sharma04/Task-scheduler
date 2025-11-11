from flask import Flask, render_template, request, jsonify
from transformers import pipeline
import json
import os
from datetime import datetime
import re

app = Flask(__name__)

# Initialize DistilGPT2 AI Model
print("Loading AI model... This may take a minute on first run.")
ai_model = pipeline('text-generation', model='distilgpt2')
print("AI model loaded successfully!")

# File to store tasks
TASKS_FILE = 'tasks.json'

# Load tasks from file
def load_tasks():
    if os.path.exists(TASKS_FILE):
        with open(TASKS_FILE, 'r') as f:
            return json.load(f)
    return {'active': [], 'history': []}

# Save tasks to file
def save_tasks(tasks):
    with open(TASKS_FILE, 'w') as f:
        json.dump(tasks, f, indent=2)

# AI Priority Calculation
def calculate_ai_priority(task_description, estimated_time, user_priority):
    priority_weights = {'high': 3, 'medium': 2, 'low': 1}
    urgency_keywords = ['urgent', 'asap', 'important', 'critical', 'deadline', 'today', 'now', 'emergency']
    
    task_lower = task_description.lower()
    has_urgent_keyword = any(keyword in task_lower for keyword in urgency_keywords)
    
    score = priority_weights.get(user_priority, 2)
    if has_urgent_keyword:
        score += 2
    if estimated_time <= 30:
        score += 1
    
    return min(score, 5)

# AI Task Suggestions using DistilGPT2
def get_ai_suggestions(task_description):
    try:
        prompt = f"Task: {task_description}\nSuggestions for completing this task:"
        
        result = ai_model(
            prompt,
            max_length=100,
            num_return_sequences=1,
            temperature=0.7,
            do_sample=True,
            pad_token_id=50256
        )
        
        generated_text = result[0]['generated_text']
        suggestions = generated_text.replace(prompt, '').strip()
        
        # Clean up the response
        sentences = re.split(r'[.!?]', suggestions)
        clean_suggestions = '. '.join([s.strip() for s in sentences[:3] if s.strip()])
        
        return clean_suggestions if clean_suggestions else "Break task into smaller steps, set a timer, and eliminate distractions."
    except Exception as e:
        print(f"AI Error: {e}")
        return "Focus on one step at a time and track your progress."

# Schedule tasks intelligently
def schedule_tasks(tasks):
    sorted_tasks = sorted(tasks, key=lambda x: x['aiPriority'], reverse=True)
    
    now = datetime.now()
    scheduled = []
    current_time = now
    
    for task in sorted_tasks:
        start_time = current_time
        end_time = datetime.fromtimestamp(
            current_time.timestamp() + task['estimatedTime'] * 60
        )
        
        scheduled.append({
            **task,
            'scheduledStart': start_time.strftime('%I:%M %p'),
            'scheduledEnd': end_time.strftime('%I:%M %p'),
            'status': 'scheduled'
        })
        
        # Add 10-minute break
        current_time = datetime.fromtimestamp(end_time.timestamp() + 600)
    
    return scheduled

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/tasks', methods=['GET'])
def get_tasks():
    tasks = load_tasks()
    return jsonify(tasks)

@app.route('/api/tasks/add', methods=['POST'])
def add_task():
    data = request.json
    tasks = load_tasks()
    
    task_description = data.get('task')
    estimated_time = int(data.get('estimatedTime'))
    user_priority = data.get('priority')
    
    ai_priority = calculate_ai_priority(task_description, estimated_time, user_priority)
    ai_suggestions = get_ai_suggestions(task_description)
    
    new_task = {
        'id': datetime.now().timestamp(),
        'task': task_description,
        'estimatedTime': estimated_time,
        'priority': user_priority,
        'aiPriority': ai_priority,
        'aiSuggestions': ai_suggestions,
        'addedAt': datetime.now().strftime('%Y-%m-%d %I:%M %p'),
        'status': 'pending'
    }
    
    tasks['active'].append(new_task)
    save_tasks(tasks)
    
    return jsonify({'success': True, 'task': new_task})

@app.route('/api/tasks/delete/<float:task_id>', methods=['DELETE'])
def delete_task(task_id):
    tasks = load_tasks()
    tasks['active'] = [t for t in tasks['active'] if t['id'] != task_id]
    save_tasks(tasks)
    return jsonify({'success': True})

@app.route('/api/tasks/schedule', methods=['POST'])
def generate_schedule():
    tasks = load_tasks()
    scheduled = schedule_tasks(tasks['active'])
    return jsonify({'scheduled': scheduled})

@app.route('/api/tasks/complete/<float:task_id>', methods=['POST'])
def complete_task(task_id):
    tasks = load_tasks()
    
    # Find task in active list
    task = next((t for t in tasks['active'] if t['id'] == task_id), None)
    
    if task:
        task['status'] = 'completed'
        task['completedAt'] = datetime.now().strftime('%Y-%m-%d %I:%M %p')
        
        # Move to history
        tasks['history'].insert(0, task)
        tasks['active'] = [t for t in tasks['active'] if t['id'] != task_id]
        
        save_tasks(tasks)
        return jsonify({'success': True})
    
    return jsonify({'success': False, 'error': 'Task not found'}), 404

@app.route('/api/history', methods=['GET'])
def get_history():
    tasks = load_tasks()
    return jsonify({'history': tasks['history'][:50]})  # Last 50 tasks

@app.route('/api/history/clear', methods=['DELETE'])
def clear_history():
    tasks = load_tasks()
    tasks['history'] = []
    save_tasks(tasks)
    return jsonify({'success': True})

if __name__ == '__main__':
    print("\n" + "="*50)
    print("🚀 AI Task Scheduler Starting...")
    print("="*50)
    print("📍 Open your browser and go to: http://localhost:5000")
    print("="*50 + "\n")
    app.run(debug=True, port=5000)