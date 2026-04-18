class Chatbot {
    constructor() {
        this.isOpen = false;
        this.messages = [];
        this.initializeChatbot();
        this.loadPreviousMessages();
    }

    initializeChatbot() {
        // Create chatbot HTML if not exists
        if (!document.getElementById('chatbotWidget')) {
            this.createChatbotHTML();
        }
        
        // Add event listeners
        document.querySelector('.chatbot-toggle').addEventListener('click', () => this.toggleChat());
        document.querySelector('#chatbotInput').addEventListener('keypress', (e) => {
            if (e.key === 'Enter') this.sendMessage();
        });
        document.querySelector('#sendChatButton').addEventListener('click', () => this.sendMessage());
        
        // Add welcome message
        this.addBotMessage("Hello! I'm your campus placement assistant. How can I help you today?");
    }

    createChatbotHTML() {
        const chatbotHTML = `
        <div class="chatbot-widget" id="chatbotWidget">
            <div class="chatbot-header">
                <div class="d-flex align-items-center">
                    <div class="chatbot-avatar">
                        <i class="fas fa-robot"></i>
                    </div>
                    <div class="ms-3">
                        <h6 class="mb-0">Placement Assistant</h6>
                        <small class="text-muted">AI-powered help</small>
                    </div>
                </div>
                <button class="btn btn-sm btn-link text-white" onclick="window.chatbot.toggleChat()">
                    <i class="fas fa-times"></i>
                </button>
            </div>
            <div class="chatbot-body" id="chatbotBody">
                <!-- Messages will appear here -->
            </div>
            <div class="chatbot-input">
                <input type="text" id="chatbotInput" placeholder="Type your question...">
                <button id="sendChatButton">
                    <i class="fas fa-paper-plane"></i>
                </button>
            </div>
        </div>
        <button class="chatbot-toggle" onclick="window.chatbot.toggleChat()">
            <i class="fas fa-comments"></i>
        </button>`;
        
        document.body.insertAdjacentHTML('beforeend', chatbotHTML);
    }

    toggleChat() {
        const widget = document.getElementById('chatbotWidget');
        const toggleBtn = document.querySelector('.chatbot-toggle');
        
        this.isOpen = !this.isOpen;
        
        if (this.isOpen) {
            widget.style.display = 'block';
            toggleBtn.style.display = 'none';
            setTimeout(() => {
                widget.classList.add('open');
                document.getElementById('chatbotInput').focus();
            }, 10);
        } else {
            widget.classList.remove('open');
            setTimeout(() => {
                widget.style.display = 'none';
                toggleBtn.style.display = 'flex';
            }, 300);
        }
    }

    addBotMessage(text) {
        this.addMessage(text, 'bot');
    }

    addUserMessage(text) {
        this.addMessage(text, 'user');
    }

    addMessage(text, sender) {
        const message = {
            text: text,
            sender: sender,
            timestamp: new Date().toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'})
        };
        
        this.messages.push(message);
        this.saveMessages();
        this.displayMessage(message);
        
        // Scroll to bottom
        const body = document.getElementById('chatbotBody');
        body.scrollTop = body.scrollHeight;
    }

    displayMessage(message) {
        const body = document.getElementById('chatbotBody');
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${message.sender}`;
        
        const messageText = document.createElement('div');
        messageText.className = 'message-text';
        messageText.textContent = message.text;
        
        const messageTime = document.createElement('div');
        messageTime.className = 'message-time';
        messageTime.textContent = message.timestamp;
        
        messageDiv.appendChild(messageText);
        messageDiv.appendChild(messageTime);
        body.appendChild(messageDiv);
    }

    async sendMessage() {
        const input = document.getElementById('chatbotInput');
        const message = input.value.trim();
        
        if (!message) return;
        
        // Add user message
        this.addUserMessage(message);
        input.value = '';
        
        // Show typing indicator
        this.showTypingIndicator();
        
        try {
            // Send to server
            const response = await fetch('/chatbot', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ message: message })
            });
            
            const data = await response.json();
            
            // Remove typing indicator
            this.removeTypingIndicator();
            
            // Add bot response
            if (data.response) {
                this.addBotMessage(data.response);
            } else {
                this.addBotMessage("I'm sorry, I didn't understand that. Can you rephrase?");
            }
            
        } catch (error) {
            this.removeTypingIndicator();
            this.addBotMessage("I'm having trouble connecting. Please try again later.");
            console.error('Chatbot error:', error);
        }
    }

    showTypingIndicator() {
        const body = document.getElementById('chatbotBody');
        const typingDiv = document.createElement('div');
        typingDiv.className = 'message bot typing';
        typingDiv.id = 'typingIndicator';
        typingDiv.innerHTML = `
            <div class="message-text">
                <span class="typing-dots">
                    <span>.</span>
                    <span>.</span>
                    <span>.</span>
                </span>
            </div>
        `;
        body.appendChild(typingDiv);
        body.scrollTop = body.scrollHeight;
    }

    removeTypingIndicator() {
        const typing = document.getElementById('typingIndicator');
        if (typing) {
            typing.remove();
        }
    }

    saveMessages() {
        // Save last 50 messages to localStorage
        const toSave = this.messages.slice(-50);
        localStorage.setItem('placement_chatbot_messages', JSON.stringify(toSave));
    }

    loadPreviousMessages() {
        const saved = localStorage.getItem('placement_chatbot_messages');
        if (saved) {
            try {
                this.messages = JSON.parse(saved);
                this.messages.forEach(msg => this.displayMessage(msg));
            } catch (e) {
                localStorage.removeItem('placement_chatbot_messages');
            }
        }
    }

    // Predefined responses
    getPredefinedResponses() {
        return {
            // Greetings
            'hello': 'Hello! How can I help you with campus placements today?',
            'hi': 'Hi there! How can I assist you?',
            'good morning': 'Good morning! Ready to help with your placement queries.',
            'good afternoon': 'Good afternoon! How can I assist you today?',
            'good evening': 'Good evening! How can I help you?',
            
            // Job related
            'job': 'You can view all available jobs in your dashboard under "Job Opportunities". You can filter by department, package, and location.',
            'jobs': 'Check the "Job Opportunities" section in your dashboard. Use filters to find relevant positions.',
            'apply': 'To apply for a job: 1. Go to Job Opportunities 2. Click "Apply" on the desired job 3. Upload your resume if not already uploaded 4. Submit application',
            'application': 'Check your application status in the "My Applications" section. You can see if you\'ve been shortlisted, selected, or rejected.',
            
            // Resume related
            'resume': 'Upload your resume in the profile section. Supported formats: PDF, DOC, DOCX (Max 2MB). Make sure to include your skills, projects, and achievements.',
            'upload resume': 'Go to Profile > Upload Resume. Make sure your resume is updated and includes relevant information.',
            'resume tips': 'Resume tips: 1. Keep it 1-2 pages 2. Use clear headings 3. Include relevant skills 4. Add projects with descriptions 5. Mention achievements with metrics',
            
            // Interview related
            'interview': 'Interview schedules will be posted on your dashboard. Check regularly! Prepare by researching the company and practicing common questions.',
            'interview tips': 'Interview tips: 1. Research the company 2. Practice common questions 3. Dress appropriately 4. Be punctual 5. Ask questions 6. Follow up after',
            'schedule': 'Interview schedules are managed by the placement cell. You\'ll receive notifications when scheduled.',
            
            // Placement related
            'placement': 'The placement cell coordinates with companies for campus drives. Check notifications for upcoming drives.',
            'drive': 'Upcoming drives are listed in the dashboard. Make sure your profile is complete to be eligible.',
            'company': 'You can see company profiles in the job details. Research companies before applying.',
            
            // Academic related
            'marks': 'Your academic records are maintained by your department. Contact your class incharge for marks related queries.',
            'cgpa': 'CGPA requirements vary by company. Most companies require minimum 6.0 CGPA. Check individual job postings for specific requirements.',
            'eligibility': 'Eligibility criteria are specified in each job posting. Common requirements: minimum CGPA, no active backlogs, specific department.',
            
            // Contact related
            'contact': 'Contact placement office at placement@college.edu or call: 123-456-7890',
            'help': 'I can help with: job applications, resume uploads, interview preparation, placement queries. What do you need help with?',
            'support': 'For technical support, email support@campusplace.com or contact your system administrator.',
            
            // Default
            'default': 'I\'m here to help with placement queries. You can ask me about: jobs, applications, resume, interviews, or contact information.'
        };
    }

    findResponse(userMessage) {
        const responses = this.getPredefinedResponses();
        const lowerMessage = userMessage.toLowerCase();
        
        // Check for exact matches first
        for (const [keyword, response] of Object.entries(responses)) {
            if (lowerMessage === keyword) {
                return response;
            }
        }
        
        // Check for keywords
        for (const [keyword, response] of Object.entries(responses)) {
            if (lowerMessage.includes(keyword)) {
                return response;
            }
        }
        
        // Use AI response if available, otherwise default
        return responses['default'];
    }
}

// Initialize chatbot when page loads
document.addEventListener('DOMContentLoaded', function() {
    window.chatbot = new Chatbot();
});

// Add CSS for chatbot
const chatbotCSS = `
.chatbot-widget {
    position: fixed;
    bottom: 20px;
    right: 20px;
    width: 350px;
    height: 500px;
    background: white;
    border-radius: 15px;
    box-shadow: 0 5px 25px rgba(0,0,0,0.2);
    display: none;
    flex-direction: column;
    z-index: 10000;
    overflow: hidden;
    transform: translateY(20px);
    opacity: 0;
    transition: transform 0.3s, opacity 0.3s;
}

.chatbot-widget.open {
    transform: translateY(0);
    opacity: 1;
}

.chatbot-header {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    padding: 15px;
    display: flex;
    justify-content: space-between;
    align-items: center;
}

.chatbot-avatar {
    width: 40px;
    height: 40px;
    background: rgba(255,255,255,0.2);
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.2rem;
}

.chatbot-body {
    flex: 1;
    padding: 15px;
    overflow-y: auto;
    background: #f8f9fa;
}

.chatbot-input {
    padding: 15px;
    border-top: 1px solid #dee2e6;
    background: white;
    display: flex;
    gap: 10px;
}

.chatbot-input input {
    flex: 1;
    padding: 10px 15px;
    border: 1px solid #dee2e6;
    border-radius: 25px;
    outline: none;
    transition: border-color 0.3s;
}

.chatbot-input input:focus {
    border-color: #667eea;
}

.chatbot-input button {
    width: 45px;
    height: 45px;
    border-radius: 50%;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    border: none;
    cursor: pointer;
    transition: transform 0.3s;
}

.chatbot-input button:hover {
    transform: scale(1.05);
}

.chatbot-toggle {
    position: fixed;
    bottom: 20px;
    right: 20px;
    width: 60px;
    height: 60px;
    border-radius: 50%;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    border: none;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.5rem;
    box-shadow: 0 4px 15px rgba(102, 126, 234, 0.4);
    z-index: 9999;
    transition: transform 0.3s;
}

.chatbot-toggle:hover {
    transform: scale(1.1);
}

.message {
    margin-bottom: 15px;
    max-width: 80%;
    animation: fadeIn 0.3s;
}

.message.bot {
    align-self: flex-start;
}

.message.user {
    align-self: flex-end;
    margin-left: auto;
}

.message-text {
    padding: 10px 15px;
    border-radius: 15px;
    font-size: 0.9rem;
    line-height: 1.4;
}

.message.bot .message-text {
    background: white;
    border: 1px solid #dee2e6;
    border-bottom-left-radius: 5px;
}

.message.user .message-text {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    border-bottom-right-radius: 5px;
}

.message-time {
    font-size: 0.7rem;
    color: #6c757d;
    margin-top: 5px;
    padding: 0 5px;
}

.message.bot .message-time {
    text-align: left;
}

.message.user .message-time {
    text-align: right;
}

.typing-dots {
    display: inline-flex;
    gap: 2px;
}

.typing-dots span {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #6c757d;
    animation: typing 1.4s infinite;
}

.typing-dots span:nth-child(2) {
    animation-delay: 0.2s;
}

.typing-dots span:nth-child(3) {
    animation-delay: 0.4s;
}

@keyframes typing {
    0%, 60%, 100% {
        transform: translateY(0);
        opacity: 0.6;
    }
    30% {
        transform: translateY(-5px);
        opacity: 1;
    }
}

@keyframes fadeIn {
    from {
        opacity: 0;
        transform: translateY(10px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

@media (max-width: 768px) {
    .chatbot-widget {
        width: calc(100% - 40px);
        height: calc(100vh - 100px);
        bottom: 10px;
        right: 10px;
    }
    
    .chatbot-toggle {
        bottom: 10px;
        right: 10px;
    }
}
`;

// Add chatbot CSS to page
const style = document.createElement('style');
style.textContent = chatbotCSS;
document.head.appendChild(style);