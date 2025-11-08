document.addEventListener('DOMContentLoaded', () => {
    // --- Chat Elements ---
    const chatMessages = document.getElementById('chatMessages');
    const chatInput = document.getElementById('chatInput');
    const sendTextBtn = document.getElementById('sendTextBtn');
    const recordAudioBtn = document.getElementById('recordAudioBtn');
    const stopRecordBtn = document.getElementById('stopRecordBtn');

    const docFileUpload = document.getElementById('docFileUpload');
    const fileUploadStatus = document.getElementById('file-upload-status');

    const statusDiv = document.getElementById('status');
    const newChatBtn = document.getElementById('newChatBtn');
    const themeToggle = document.getElementById('themeToggle');

    let mediaRecorder;
    let audioChunks = [];
    let currentTranscription = '';

    let currentSessionId = (typeof CURRENT_SESSION_ID !== 'undefined' && CURRENT_SESSION_ID !== 'null') ? CURRENT_SESSION_ID : null;

    // --- Theme Toggle Functionality ---
    function setupThemeToggle() {
        if (themeToggle) {
            themeToggle.addEventListener('click', toggleTheme);
        }
    }

    function toggleTheme() {
        const currentTheme = document.documentElement.getAttribute('data-theme');
        const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
        setTheme(newTheme);
        localStorage.setItem('theme', newTheme);
    }

    function setTheme(theme) {
        document.documentElement.setAttribute('data-theme', theme);
        if (themeToggle) {
            themeToggle.textContent = theme === 'dark' ? '☀️' : '🌙';
            themeToggle.title = theme === 'dark' ? 'Switch to Light Mode' : 'Switch to Dark Mode';
        }
    }

    function loadThemePreference() {
        const savedTheme = localStorage.getItem('theme') || 'light';
        setTheme(savedTheme);
    }

    // Initialize theme toggle and load preference
    setupThemeToggle();
    loadThemePreference();

    // --- (Utility Functions: addMessage, createMessagePair, updateStatus - No Change) ---
    function addMessage(content, type, time = new Date().toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'})) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${type}-message`;
        messageDiv.innerHTML = `
            <div class="message-content">${content}</div>
            <div class="message-time">${time}</div>
        `;
        messageDiv.classList.add('unpaired');
        chatMessages.appendChild(messageDiv);
        chatMessages.scrollTop = chatMessages.scrollHeight;
        return messageDiv;
    }

    function createMessagePair(aiMessageElement, summaryId) {
        const userMessageElement = chatMessages.querySelector('.message.user-message.unpaired');
        
        if (userMessageElement) {
            const pairDiv = document.createElement('div');
            pairDiv.className = 'message-pair';
            pairDiv.dataset.summaryId = summaryId;

            pairDiv.appendChild(userMessageElement);
            pairDiv.appendChild(aiMessageElement);

            const deleteBtn = document.createElement('button');
            deleteBtn.className = 'delete-btn';
            deleteBtn.innerHTML = '×';
            pairDiv.appendChild(deleteBtn);

            chatMessages.appendChild(pairDiv);
            userMessageElement.classList.remove('unpaired');
            aiMessageElement.classList.remove('unpaired');
        } else {
            aiMessageElement.classList.remove('unpaired');
        }
    }

    function updateStatus(message, isError = false) {
        statusDiv.textContent = message;
        statusDiv.style.color = isError ? '#721c24' : '#2980b9';
    }

    // --- (Send Text Message & Audio Recording - No Change) ---
    function handleSendText() {
        const text = chatInput.value.trim();
        if (text) {
            addMessage(`<strong>You:</strong> ${text}`, 'user');
            chatInput.value = '';
            generateAndSaveSummary(text);
        }
    }
    sendTextBtn.onclick = handleSendText;
    chatInput.onkeypress = (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendTextBtn.click();
        }
    };

    recordAudioBtn.onclick = async () => {
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            mediaRecorder = new MediaRecorder(stream);
            mediaRecorder.start();

            mediaRecorder.ondataavailable = event => {
                audioChunks.push(event.data);
            };

            mediaRecorder.onstop = handleAudioStop;

            recordAudioBtn.disabled = true;
            stopRecordBtn.disabled = false;
            updateStatus('Recording...');
            addMessage('<strong>You:</strong> 🎤 Recording audio...', 'user');

        } catch (err) {
            updateStatus('Error: Could not access microphone.', true);
            console.error("Microphone error:", err);
            const lastMessage = chatMessages.lastElementChild;
            if (lastMessage && lastMessage.textContent.includes('Recording audio...')) {
                lastMessage.remove();
            }
        }
    };

    stopRecordBtn.onclick = () => {
        if (mediaRecorder && mediaRecorder.state !== 'inactive') {
            mediaRecorder.stop();
        }
        recordAudioBtn.disabled = false;
        stopRecordBtn.disabled = true;
        updateStatus('Recording stopped. Processing...');
    };

    async function handleAudioStop() {
        const audioBlob = new Blob(audioChunks, { type: 'audio/webm' });
        audioChunks = [];
        const formData = new FormData();
        formData.append('audio_data', audioBlob);

        updateStatus('Transcribing...');
        try {
            const response = await fetch('/transcribe', { method: 'POST', body: formData });
            const data = await response.json();

            if (response.ok) {
                currentTranscription = data.transcription;
                const lastMessage = chatMessages.querySelector('.message.user-message.unpaired');
                if (lastMessage) {
                    lastMessage.querySelector('.message-content').innerHTML = `<strong>You:</strong> ${currentTranscription}`;
                }
                updateStatus('Transcription complete. Generating summary...');
                generateAndSaveSummary(currentTranscription);
            } else {
                throw new Error(data.error || 'Unknown transcription error');
            }
        } catch (error) {
            updateStatus(`Error: ${error.message}`, true);
            addMessage(`<strong>Error:</strong> ${error.message}`, 'ai');
        }
    }

    // --- (Refactored handleSummaryResponse - No Change) ---
    function handleSummaryResponse(data) {
        currentSessionId = data.session_id;

        const aiSummaryHtml = `<strong>AI Summary:</strong><pre class="summary-pre">${data.summary}</pre>`;
        const aiMessageEl = addMessage(aiSummaryHtml, 'ai', data.timestamp);
        
        createMessagePair(aiMessageEl, data.summary_id);
        updateStatus('Summary complete.');
        
        if (data.is_new_session) {
            // This is the key: it only reloads when a *new* session is confirmed
            window.location.href = '/chat/' + data.session_id;
        }
    }

    // --- (File Upload - Modified to show file content) ---
    docFileUpload.onchange = async (event) => {
        const file = event.target.files[0];
        if (!file) return;

        fileUploadStatus.textContent = `File: ${file.name}`;
        addMessage(`<strong>You:</strong> [File: ${file.name}]`, 'user');
        updateStatus('Uploading and processing file...');
        sendTextBtn.disabled = true;

        const formData = new FormData();
        formData.append('file_upload', file);
        formData.append('session_id', currentSessionId);

        try {
            const response = await fetch('/upload_and_summarize', {
                method: 'POST',
                body: formData
            });
            const data = await response.json();

            if (response.ok) {
                // Update the user message to show the extracted text
                const lastMessage = chatMessages.querySelector('.message.user-message.unpaired');
                if (lastMessage) {
                    lastMessage.querySelector('.message-content').innerHTML = `<strong>You:</strong> [File: ${file.name}]<br><pre style="white-space: pre-wrap; font-family: inherit; margin-top: 0.5rem;">${data.transcription}</pre>`;
                }
                handleSummaryResponse(data);
            } else {
                throw new Error(data.error || 'Unknown file processing error');
            }
        } catch (error) {
            updateStatus(`Error: ${error.message}`, true);
            addMessage(`<strong>Error:</strong> ${error.message}`, 'ai');
        } finally {
            sendTextBtn.disabled = false;
            fileUploadStatus.textContent = '';
            docFileUpload.value = '';
        }
    };

    // --- (Generate and Save Summary - No Change) ---
    async function generateAndSaveSummary(text) {
        updateStatus('Generating summary...');
        sendTextBtn.disabled = true;
        
        try {
            const response = await fetch('/summarize', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ 
                    text: text,
                    session_id: currentSessionId
                })
            });
            const data = await response.json();

            if (response.ok) {
                handleSummaryResponse(data);
            } else {
                throw new Error(data.error || 'Unknown summary error');
            }
        } catch (error) {
            updateStatus(`Error: ${error.message}`, true);
            addMessage(`<strong>Error:</strong> ${error.message}`, 'ai');
        } finally {
            sendTextBtn.disabled = false;
        }
    }

    // --- *** THIS IS THE FIX *** ---
    newChatBtn.onclick = (event) => {
        // Stop the <a> tag from navigating immediately
        event.preventDefault(); 
        
        if (confirm('Are you sure you want to start a new chat?')) {
            // 1. Set the session ID to null
            currentSessionId = null;
            
            // 2. Clear the messages on screen
            chatMessages.innerHTML = '';
            
            // 3. Update the status
            updateStatus('New chat started. Your next message will create a new session.');

            // 4. (REMOVED) Do NOT reload the page here.
            // window.location.href = '/dashboard'; <-- THIS WAS THE BUG
        }
    };

    // --- (Delete Message - No Change) ---
    chatMessages.addEventListener('click', async (event) => {
        if (event.target.classList.contains('delete-btn')) {
            const messagePair = event.target.closest('.message-pair');
            const summaryId = messagePair.dataset.summaryId;

            if (summaryId && confirm('Are you sure you want to delete this entry?')) {
                try {
                    updateStatus('Deleting...');
                    const response = await fetch(`/delete_summary/${summaryId}`, { method: 'DELETE' });
                    const data = await response.json();

                    if (response.ok) {
                        messagePair.style.transition = 'opacity 0.3s ease, transform 0.3s ease';
                        messagePair.style.opacity = '0';
                        messagePair.style.transform = 'scale(0.95)';
                        setTimeout(() => {
                            messagePair.remove();
                            updateStatus('Entry deleted.');
                        }, 300);
                    } else {
                        throw new Error(data.error || 'Could not delete summary.');
                    }
                } catch (error) {
                    updateStatus(`Error: ${error.message}`, true);
                }
            }
        }
    });

    // --- Appointment Change Request ---
    document.addEventListener('click', async (event) => {
        if (event.target.classList.contains('request-change-btn')) {
            const appointmentId = event.target.dataset.appointmentId;
            const newDate = prompt('Enter new date and time (YYYY-MM-DDTHH:MM):');
            const reason = prompt('Reason for change:');

            if (newDate && reason) {
                try {
                    updateStatus('Submitting change request...');
                    const response = await fetch(`/request_appointment_change/${appointmentId}`, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
                        body: new URLSearchParams({
                            new_date: newDate,
                            reason: reason
                        })
                    });
                    const data = await response.json();

                    if (response.ok) {
                        updateStatus('Change request submitted successfully.');
                        alert('Your change request has been submitted.');
                    } else {
                        throw new Error(data.error || 'Failed to submit change request.');
                    }
                } catch (error) {
                    updateStatus(`Error: ${error.message}`, true);
                }
            }
        }
    });
    
    chatMessages.scrollTop = chatMessages.scrollHeight;
});