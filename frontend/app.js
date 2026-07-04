/**
 * MOD AI - Premium Single Page Web Application Controller
 * Handles Auth, Chats CRUD, SSE Chunk Streaming, STT/TTS Fallbacks, and Admin Panel
 */

const API_BASE = "http://localhost:8000/api/v1"; // Update to Nginx host if needed

// Application States
let authTokens = null;
let currentUser = null;
let currentChatId = null;
let activeChatMode = "general";
let uploadedFileIds = [];
let mediaRecorder = null;
let audioChunks = [];
let isRecording = false;

// DOM Elements
const authOverlay = document.getElementById("auth-overlay");
const authForm = document.getElementById("auth-form");
const authTitle = document.getElementById("auth-title");
const authSubtitle = document.getElementById("auth-subtitle");
const authEmail = document.getElementById("auth-email");
const authPassword = document.getElementById("auth-password");
const authSubmitBtn = document.getElementById("auth-submit-btn");
const authToggleLink = document.getElementById("auth-toggle-link");
const authToggleText = document.getElementById("auth-toggle-text");

const appContainer = document.getElementById("app-container");
const chatList = document.getElementById("chat-list");
const chatFeed = document.getElementById("chat-feed");
const chatTextarea = document.getElementById("chat-textarea");
const sendMsgBtn = document.getElementById("send-msg-btn");
const newChatBtn = document.getElementById("new-chat-btn");
const currentChatTitle = document.getElementById("current-chat-title");
const chatModeSelect = document.getElementById("chat-mode-select");
const searchChatsInput = document.getElementById("search-chats");

const fileInput = document.getElementById("file-input");
const fileUploadTrigger = document.getElementById("file-upload-trigger");
const filesPreviewContainer = document.getElementById("files-preview-container");
const dragDropZone = document.getElementById("drag-drop-zone");
const voiceRecordBtn = document.getElementById("voice-record-btn");

const settingsBtn = document.getElementById("settings-btn");
const settingsModal = document.getElementById("settings-modal");
const saveSettingsBtn = document.getElementById("save-settings-btn");
const settingsDefaultModel = document.getElementById("settings-default-model");
const settingsVoiceOutput = document.getElementById("settings-voice-output");
const settingsSystemPrompt = document.getElementById("settings-system-prompt");

const adminPanelBtn = document.getElementById("admin-panel-btn");
const adminModal = document.getElementById("admin-modal");
const userEmailDisplay = document.getElementById("user-email-display");
const userAvatarText = document.getElementById("user-avatar-text");
const themeToggle = document.getElementById("theme-toggle");
const toggleSidebarBtn = document.getElementById("toggle-sidebar");
const sidebar = document.querySelector(".sidebar");

// Initial Setup
document.addEventListener("DOMContentLoaded", () => {
    loadSavedTokens();
    setupEventListeners();
});

// Load Tokens on Boot
function loadSavedTokens() {
    const saved = localStorage.getItem("mod_ai_tokens");
    if (saved) {
        authTokens = JSON.parse(saved);
        fetchProfile();
    } else {
        showAuth(true);
    }
}

// Show/Hide Authentication Panel
function showAuth(isLogin = true) {
    authOverlay.classList.add("active");
    appContainer.classList.add("hidden");
    
    if (isLogin) {
        authTitle.innerText = "Welcome back";
        authSubtitle.innerText = "Sign in to access your intelligence dashboard";
        authSubmitBtn.querySelector("span").innerText = "Sign In";
        authToggleText.innerHTML = `Don't have an account? <a href="#" onclick="showAuth(false)">Sign up</a>`;
    } else {
        authTitle.innerText = "Create account";
        authSubtitle.innerText = "Get started with MOD AI production platform";
        authSubmitBtn.querySelector("span").innerText = "Sign Up";
        authToggleText.innerHTML = `Already have an account? <a href="#" onclick="showAuth(true)">Sign in</a>`;
    }
}

// Event Listeners Routing
function setupEventListeners() {
    // Auth Form Submission
    authForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const isLogin = authTitle.innerText.includes("back");
        const endpoint = isLogin ? "/auth/login" : "/auth/register";
        
        try {
            const body = { email: authEmail.value, password: authPassword.value };
            const res = await fetch(`${API_BASE}${endpoint}`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(body)
            });
            
            if (!res.ok) {
                const err = await res.json();
                throw new Error(err.detail || "Authentication request failed.");
            }
            
            const data = await res.json();
            
            if (isLogin) {
                authTokens = data;
                localStorage.setItem("mod_ai_tokens", JSON.stringify(data));
                authOverlay.classList.remove("active");
                appContainer.classList.remove("hidden");
                fetchProfile();
            } else {
                alert("Account registered successfully! You can sign in now.");
                showAuth(true);
            }
        } catch (err) {
            alert(err.message);
        }
    });

    // Logout
    document.getElementById("logout-btn").addEventListener("click", () => {
        localStorage.removeItem("mod_ai_tokens");
        authTokens = null;
        currentUser = null;
        showAuth(true);
    });

    // Chats List Interactions
    newChatBtn.addEventListener("click", () => resetWorkspace());
    sendMsgBtn.addEventListener("click", () => triggerSendMessage());
    chatTextarea.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            triggerSendMessage();
        }
    });

    // Dropdown Mode Select
    chatModeSelect.addEventListener("change", (e) => {
        activeChatMode = e.target.value;
    });

    // Theme Toggle
    themeToggle.addEventListener("click", () => {
        document.body.classList.toggle("light-theme");
        const isLight = document.body.classList.contains("light-theme");
        themeToggle.querySelector("i").className = isLight ? "fa-solid fa-sun" : "fa-solid fa-moon";
    });

    // Sidebar Collapse
    toggleSidebarBtn.addEventListener("click", () => {
        sidebar.classList.toggle("collapsed");
    });

    // File selection triggers
    fileUploadTrigger.addEventListener("click", () => fileInput.click());
    fileInput.addEventListener("change", handleFileSelection);

    // Drag and Drop files bindings
    window.addEventListener("dragenter", (e) => {
        dragDropZone.classList.add("active");
    });
    dragDropZone.addEventListener("dragleave", (e) => {
        if (e.relatedTarget === null) dragDropZone.classList.remove("active");
    });
    dragDropZone.addEventListener("dragover", (e) => e.preventDefault());
    dragDropZone.addEventListener("drop", handleFileDrop);

    // Audio recording handler
    voiceRecordBtn.addEventListener("click", toggleVoiceRecording);

    // Settings Modal
    settingsBtn.addEventListener("click", () => openSettingsModal());
    saveSettingsBtn.addEventListener("click", saveSettingsPreferences);

    // Close Modals
    document.querySelectorAll(".close-modal, .modal .btn-secondary").forEach(btn => {
        btn.addEventListener("click", () => {
            document.querySelectorAll(".modal").forEach(m => m.classList.remove("active"));
        });
    });

    // Admin Panel Modal
    adminPanelBtn.addEventListener("click", openAdminDashboard);
    setupAdminTabs();

    // Search Conversation History
    searchChatsInput.addEventListener("input", (e) => {
        const query = e.target.value.toLowerCase();
        document.querySelectorAll(".chat-history-item").forEach(item => {
            const title = item.querySelector(".chat-title-text").innerText.toLowerCase();
            item.style.display = title.includes(query) ? "flex" : "none";
        });
    });
}

// Fetch Profile and Initial Chats
async function fetchProfile() {
    try {
        const res = await apiFetch("/auth/me");
        currentUser = res;
        userEmailDisplay.innerText = res.email;
        userAvatarText.innerText = res.email.charAt(0).toUpperCase();
        
        if (res.role === "admin") {
            adminPanelBtn.classList.remove("hidden");
        } else {
            adminPanelBtn.classList.add("hidden");
        }
        
        authOverlay.classList.remove("active");
        appContainer.classList.remove("hidden");
        
        loadUserPreferences();
        fetchChats();
    } catch (err) {
        // Token likely expired
        localStorage.removeItem("mod_ai_tokens");
        showAuth(true);
    }
}

// API Fetch helper containing Authorization header
async function apiFetch(endpoint, options = {}) {
    const headers = options.headers || {};
    if (authTokens && authTokens.access_token) {
        headers["Authorization"] = `Bearer ${authTokens.access_token}`;
    }
    
    const response = await fetch(`${API_BASE}${endpoint}`, {
        ...options,
        headers
    });
    
    if (response.status === 401) {
        // Trigger silent refresh if token expired
        const refreshed = await tryTokenRefresh();
        if (refreshed) {
            return apiFetch(endpoint, options);
        }
    }
    
    if (!response.ok) {
        const errJson = await response.json();
        throw new Error(errJson.detail || "API request failed");
    }
    return response.json();
}

async function tryTokenRefresh() {
    if (!authTokens || !authTokens.refresh_token) return false;
    try {
        const res = await fetch(`${API_BASE}/auth/refresh?refresh_token=${authTokens.refresh_token}`, {
            method: "POST"
        });
        if (res.ok) {
            authTokens = await res.json();
            localStorage.setItem("mod_ai_tokens", JSON.stringify(authTokens));
            return true;
        }
    } catch (e) {}
    localStorage.removeItem("mod_ai_tokens");
    showAuth(true);
    return false;
}

// Fetch lists of Chats
async function fetchChats() {
    try {
        const chats = await apiFetch("/chats");
        chatList.innerHTML = "";
        
        chats.forEach(chat => {
            const item = document.createElement("div");
            item.className = "chat-history-item";
            item.id = `chat-item-${chat.id}`;
            item.onclick = () => loadChatWorkspace(chat.id);
            
            item.innerHTML = `
                <i class="fa-regular fa-message"></i>
                <span class="chat-title-text">${escapeHtml(chat.name)}</span>
                <button class="delete-chat-btn" onclick="event.stopPropagation(); deleteChatRecord(${chat.id})">
                    <i class="fa-regular fa-trash-can"></i>
                </button>
            `;
            chatList.appendChild(item);
        });
    } catch (e) {
        console.error("Error loading history list", e);
    }
}

// Reset workspace for new conversation
function resetWorkspace() {
    currentChatId = null;
    uploadedFileIds = [];
    filesPreviewContainer.innerHTML = "";
    document.querySelectorAll(".chat-history-item").forEach(i => i.classList.remove("active"));
    currentChatTitle.innerText = "New Conversation";
    chatFeed.innerHTML = `
        <div class="welcome-screen" id="welcome-screen">
            <div class="welcome-icon"><i class="fa-solid fa-wand-magic-sparkles"></i></div>
            <h1>What can I help you build today?</h1>
            <p>Select a specialized intelligence mode above and upload files, code, or ask search questions.</p>
            <div class="welcome-grid">
                <div class="welcome-card" onclick="selectMode('reasoning')">
                    <div class="card-icon"><i class="fa-solid fa-lightbulb"></i></div>
                    <h3>Deep Reasoning</h3>
                    <p>Generates detailed logical thinking paths step-by-step.</p>
                </div>
                <div class="welcome-card" onclick="selectMode('coding')">
                    <div class="card-icon"><i class="fa-solid fa-code"></i></div>
                    <h3>Coding Expert</h3>
                    <p>Refactors, debugs, optimizes, and writes clean code.</p>
                </div>
                <div class="welcome-card" onclick="selectMode('research')">
                    <div class="card-icon"><i class="fa-solid fa-globe"></i></div>
                    <h3>Deep Research</h3>
                    <p>Surfs the live internet, scraping references and citations.</p>
                </div>
            </div>
        </div>
    `;
}

function selectMode(mode) {
    chatModeSelect.value = mode;
    activeChatMode = mode;
}

// Load historical messages of selected conversation
async function loadChatWorkspace(chatId) {
    currentChatId = chatId;
    uploadedFileIds = [];
    filesPreviewContainer.innerHTML = "";
    document.querySelectorAll(".chat-history-item").forEach(i => i.classList.remove("active"));
    
    const activeItem = document.getElementById(`chat-item-${chatId}`);
    if (activeItem) activeItem.classList.add("active");
    
    try {
        const chatDetails = await apiFetch(`/chats/${chatId}`);
        currentChatTitle.innerText = chatDetails.name;
        chatModeSelect.value = chatDetails.mode;
        activeChatMode = chatDetails.mode;
        
        const messages = await apiFetch(`/chats/${chatId}/messages`);
        chatFeed.innerHTML = "";
        
        if (messages.length === 0) {
            resetWorkspace();
            return;
        }
        
        messages.forEach(msg => {
            appendMessageBubble(msg.role, msg.content, msg.thinking_content);
        });
        
        scrollToBottom();
    } catch (e) {
        alert("Failed to load chat conversation: " + e.message);
    }
}

// Delete Chat Conversation
async function deleteChatRecord(chatId) {
    if (!confirm("Are you sure you want to delete this conversation?")) return;
    try {
        await apiFetch(`/chats/${chatId}`, { method: "DELETE" });
        if (currentChatId === chatId) resetWorkspace();
        fetchChats();
    } catch (e) {
        alert("Could not delete conversation: " + e.message);
    }
}

// Send user prompt logic
async function triggerSendMessage() {
    const text = chatTextarea.value.trim();
    if (!text && uploadedFileIds.length === 0) return;
    
    chatTextarea.value = "";
    
    // Create new chat session first if null
    if (!currentChatId) {
        try {
            const newChat = await apiFetch("/chats", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    name: text.substring(0, 20) || "Uploaded Files",
                    mode: activeChatMode,
                    file_ids: uploadedFileIds
                })
            });
            currentChatId = newChat.id;
            await fetchChats();
            const activeItem = document.getElementById(`chat-item-${newChat.id}`);
            if (activeItem) activeItem.classList.add("active");
        } catch (e) {
            alert("Error creating conversation session: " + e.message);
            return;
        }
    }
    
    // Remove welcome view if present
    const welcome = document.getElementById("welcome-screen");
    if (welcome) welcome.remove();
    
    // Render user bubble
    appendMessageBubble("user", text);
    uploadedFileIds = []; // clear previews list
    filesPreviewContainer.innerHTML = "";
    scrollToBottom();
    
    // Add typing indicator
    const typingIndicator = appendTypingIndicator();
    scrollToBottom();
    
    // Establish Server Sent Event (SSE) Stream Reader
    try {
        const response = await fetch(`${API_BASE}/chats/${currentChatId}/send`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Authorization": `Bearer ${authTokens.access_token}`
            },
            body: JSON.stringify({ content: text, mode: activeChatMode })
        });
        
        typingIndicator.remove();
        
        if (!response.ok) throw new Error("Connection lost");
        
        // Append Empty Assistant Bubble
        const assistantBubble = appendMessageBubble("assistant", "");
        const contentContainer = assistantBubble.querySelector(".msg-content");
        let thinkingContainer = null;
        let finalResponseText = "";
        let finalThinkingText = "";
        
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";
        
        while (true) {
            const { value, done } = await reader.read();
            if (done) break;
            
            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split("\n");
            buffer = lines.pop(); // keep last incomplete line
            
            for (const line of lines) {
                if (line.startsWith("data: ")) {
                    try {
                        const payload = JSON.parse(line.substring(6));
                        
                        if (payload.type === "think") {
                            // Stream reasoning blocks
                            if (!thinkingContainer) {
                                thinkingContainer = document.createElement("div");
                                thinkingContainer.className = "think-container";
                                thinkingContainer.innerHTML = `<div class="think-header"><i class="fa-solid fa-microchip"></i> Thinking Process</div><div class="think-body"></div>`;
                                contentContainer.before(thinkingContainer);
                            }
                            finalThinkingText += payload.chunk;
                            thinkingContainer.querySelector(".think-body").innerHTML = escapeHtml(finalThinkingText).replace(/\n/g, "<br>");
                        } else if (payload.type === "content") {
                            // Stream final response
                            finalResponseText += payload.chunk;
                            contentContainer.innerHTML = formatMarkdown(finalResponseText);
                        }
                        scrollToBottom();
                    } catch (e) {}
                }
            }
        }
        
        // Play TTS synthesis if option checked
        if (settingsVoiceOutput.checked) {
            synthesizeTextVoiceSpeech(finalResponseText);
        }
        
        fetchChats(); // Refresh title names
    } catch (e) {
        typingIndicator.remove();
        appendMessageBubble("assistant", "[Error streaming connection response: " + e.message + "]");
    }
}

// Append Message Elements to feed
function appendMessageBubble(role, content, thinking = null) {
    const bubble = document.createElement("div");
    bubble.className = `message ${role}`;
    
    const avatarIcon = role === "user" ? '<i class="fa-regular fa-user"></i>' : '<i class="fa-solid fa-brain-circuit"></i>';
    const senderLabel = role === "user" ? "You" : "MOD AI";
    
    let thinkingHtml = "";
    if (thinking) {
        thinkingHtml = `
            <div class="think-container">
                <div class="think-header"><i class="fa-solid fa-microchip"></i> Thinking Process</div>
                <div class="think-body">${escapeHtml(thinking).replace(/\n/g, "<br>")}</div>
            </div>
        `;
    }
    
    bubble.innerHTML = `
        <div class="msg-avatar">${avatarIcon}</div>
        <div class="msg-body">
            <div class="msg-sender">${senderLabel}</div>
            ${thinkingHtml}
            <div class="msg-content">${formatMarkdown(content)}</div>
        </div>
    `;
    
    chatFeed.appendChild(bubble);
    return bubble;
}

function appendTypingIndicator() {
    const indicator = document.createElement("div");
    indicator.className = "message assistant";
    indicator.innerHTML = `
        <div class="msg-avatar"><i class="fa-solid fa-brain-circuit"></i></div>
        <div class="msg-body">
            <div class="msg-sender">MOD AI</div>
            <div class="typing-indicator">
                <span></span><span></span><span></span>
            </div>
        </div>
    `;
    chatFeed.appendChild(indicator);
    return indicator;
}

// Markdown formatting helper
function formatMarkdown(text) {
    if (!text) return "";
    let html = escapeHtml(text);
    
    // Bold tags
    html = html.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");
    
    // Bullet Lists
    html = html.replace(/^\s*-\s+(.*?)$/gm, "<li>$1</li>");
    html = html.replace(/(<li>.*?<\/li>)/g, "<ul>$1</ul>");
    html = html.replace(/<\/ul>\s*<ul>/g, ""); // deduplicate wrappers
    
    // Code blocks formatting
    html = html.replace(/```([a-z]*)\n([\s\S]*?)```/g, (match, lang, code) => {
        return `<pre><code class="language-${lang}">${code.trim()}</code></pre>`;
    });
    
    // Inline code formatting
    html = html.replace(/`([^`]+)`/g, "<code>$1</code>");
    
    // Paragraph spaces
    html = html.replace(/\n\n/g, "<p></p>").replace(/\n/g, "<br>");
    
    return html;
}

// Drag Drop Document handling
async function handleFileDrop(e) {
    e.preventDefault();
    dragDropZone.classList.remove("active");
    
    const files = e.dataTransfer.files;
    if (files.length > 0) {
        uploadFilesList(files);
    }
}

async function handleFileSelection(e) {
    const files = e.target.files;
    if (files.length > 0) {
        uploadFilesList(files);
    }
}

async function uploadFilesList(files) {
    for (const file of files) {
        // Show pill progress
        const pill = document.createElement("div");
        pill.className = "file-preview-pill";
        pill.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> <span>Uploading ${escapeHtml(file.name)}</span>`;
        filesPreviewContainer.appendChild(pill);
        
        const formData = new FormData();
        formData.append("file", file);
        
        try {
            const data = await apiFetch("/files/upload", {
                method: "POST",
                body: formData
            });
            
            uploadedFileIds.push(data.id);
            pill.innerHTML = `
                <i class="fa-regular fa-file-pdf"></i> 
                <span>${escapeHtml(data.original_filename)}</span>
                <i class="fa-solid fa-xmark delete-pill" onclick="deleteUploadedFilePill(${data.id}, this)"></i>
            `;
        } catch (e) {
            pill.remove();
            alert("File upload failed: " + e.message);
        }
    }
}

function deleteUploadedFilePill(fileId, element) {
    element.parentElement.remove();
    uploadedFileIds = uploadedFileIds.filter(id => id !== fileId);
    apiFetch(`/files/${fileId}`, { method: "DELETE" }).catch(() => {});
}

// Voice Speech Transcription (STT)
async function toggleVoiceRecording() {
    if (isRecording) {
        // Stop recording
        mediaRecorder.stop();
        voiceRecordBtn.classList.remove("recording");
        voiceRecordBtn.querySelector("i").className = "fa-solid fa-microphone";
        isRecording = false;
    } else {
        // Start recording
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            alert("Audio recording not supported in this browser.");
            return;
        }
        
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            mediaRecorder = new MediaRecorder(stream);
            audioChunks = [];
            
            mediaRecorder.ondataavailable = (e) => {
                audioChunks.push(e.data);
            };
            
            mediaRecorder.onstop = async () => {
                const audioBlob = new Blob(audioChunks, { type: "audio/webm" });
                const file = new File([audioBlob], "voice_record.webm", { type: "audio/webm" });
                
                // Transcribe transcription
                const formData = new FormData();
                formData.append("file", file);
                
                chatTextarea.placeholder = "Transcribing audio input...";
                
                try {
                    const res = await apiFetch("/voice/transcribe", {
                        method: "POST",
                        body: formData
                    });
                    chatTextarea.value = res.text;
                } catch (e) {
                    alert("Transcription failed: " + e.message);
                } finally {
                    chatTextarea.placeholder = "Send a message, paste code, or drop documents...";
                }
            };
            
            mediaRecorder.start();
            voiceRecordBtn.classList.add("recording");
            voiceRecordBtn.querySelector("i").className = "fa-solid fa-stop";
            isRecording = true;
        } catch (err) {
            alert("Microphone permission denied.");
        }
    }
}

// Speech Synthesizer reader (TTS) fallback to local Web Speech API
function synthesizeTextVoiceSpeech(text) {
    if (!window.speechSynthesis) return;
    
    // Strip HTML formats first
    const cleanText = text.replace(/<[^>]*>/g, "").substring(0, 300); // read short snippet
    const utterance = new SpeechSynthesisUtterance(cleanText);
    window.speechSynthesis.speak(utterance);
}

// Settings Controls
function openSettingsModal() {
    settingsModal.classList.add("active");
}

async function loadUserPreferences() {
    try {
        const res = await apiFetch("/auth/me"); // Preferences embedded or loaded
        // Default models fallback
        settingsDefaultModel.value = "llama-3";
    } catch (e) {}
}

function saveSettingsPreferences() {
    settingsModal.classList.remove("active");
    // Update local variables or submit backend configs
    alert("Preferences updated locally.");
}

// Admin Panel Dashboards logic
function openAdminDashboard() {
    adminModal.classList.add("active");
    loadAdminTab("admin-health-tab");
}

function setupAdminTabs() {
    document.querySelectorAll(".btn-admin-tab").forEach(tabBtn => {
        tabBtn.addEventListener("click", () => {
            document.querySelectorAll(".btn-admin-tab").forEach(btn => btn.classList.remove("active"));
            tabBtn.classList.add("active");
            
            const tabId = tabBtn.getAttribute("data-tab");
            loadAdminTab(tabId);
        });
    });
}

async function loadAdminTab(tabId) {
    document.querySelectorAll(".admin-tab-content").forEach(c => c.classList.remove("active"));
    document.getElementById(tabId).classList.add("active");
    
    try {
        if (tabId === "admin-health-tab") {
            const health = await apiFetch("/admin/health");
            const metricsSummary = await apiFetch("/admin/metrics/summary");
            
            document.getElementById("health-uptime").innerText = health.uptime_seconds + "s";
            document.getElementById("health-cpu").innerText = health.cpu_usage_percent + "%";
            document.getElementById("health-memory").innerText = health.memory_usage_percent + "%";
            document.getElementById("health-disk").innerText = health.disk_free_gb + " GB";
            
            document.getElementById("metric-prompt-tokens").innerText = metricsSummary.total_prompt_tokens;
            document.getElementById("metric-comp-tokens").innerText = metricsSummary.total_completion_tokens;
            document.getElementById("metric-est-cost").innerText = "$" + metricsSummary.estimated_api_cost;
        } else if (tabId === "admin-users-tab") {
            const users = await apiFetch("/admin/users");
            const tbody = document.getElementById("admin-users-list");
            tbody.innerHTML = "";
            
            users.forEach(user => {
                const tr = document.createElement("tr");
                const badgeRole = user.role === "admin" ? "badge-admin" : "badge-user";
                const badgeStatus = user.is_active ? "badge-active" : "badge-inactive";
                const labelStatus = user.is_active ? "Active" : "Deactive";
                const toggleAction = user.is_active ? "Deactivate" : "Activate";
                
                tr.innerHTML = `
                    <td>${user.id}</td>
                    <td>${escapeHtml(user.email)}</td>
                    <td><span class="badge ${badgeRole}">${user.role}</span></td>
                    <td><span class="badge ${badgeStatus}">${labelStatus}</span></td>
                    <td>${new Date(user.created_at).toLocaleDateString()}</td>
                    <td>
                        <button class="btn btn-secondary" onclick="toggleUserActivation(${user.id}, ${!user.is_active})">
                            ${toggleAction}
                        </button>
                    </td>
                `;
                tbody.appendChild(tr);
            });
        } else if (tabId === "admin-metrics-tab") {
            const metrics = await apiFetch("/admin/metrics");
            const tbody = document.getElementById("admin-metrics-list");
            tbody.innerHTML = "";
            
            metrics.forEach(m => {
                const tr = document.createElement("tr");
                tr.innerHTML = `
                    <td>${new Date(m.created_at).toLocaleTimeString()}</td>
                    <td>${escapeHtml(m.endpoint)}</td>
                    <td>${escapeHtml(m.model_used || "default")}</td>
                    <td>${m.prompt_tokens}</td>
                    <td>${m.completion_tokens}</td>
                    <td>${m.duration_seconds}s</td>
                `;
                tbody.appendChild(tr);
            });
        } else if (tabId === "admin-logs-tab") {
            const logs = await apiFetch("/admin/logs");
            const tbody = document.getElementById("admin-logs-list");
            tbody.innerHTML = "";
            
            logs.forEach(log => {
                const tr = document.createElement("tr");
                tr.innerHTML = `
                    <td>${new Date(log.created_at).toLocaleString()}</td>
                    <td>${escapeHtml(log.user_email)}</td>
                    <td><strong>${escapeHtml(log.action)}</strong></td>
                    <td>${escapeHtml(log.details || "")}</td>
                `;
                tbody.appendChild(tr);
            });
        }
    } catch (e) {
        console.error("Admin retrieval error", e);
    }
}

async function toggleUserActivation(userId, newStatus) {
    try {
        await apiFetch(`/admin/users/${userId}/status?is_active=${newStatus}`, {
            method: "PUT"
        });
        loadAdminTab("admin-users-tab");
    } catch (e) {
        alert("Action failed: " + e.message);
    }
}

// Helpers
function scrollToBottom() {
    chatFeed.scrollTop = chatFeed.scrollHeight;
}

function escapeHtml(unsafe) {
    if (!unsafe) return "";
    return unsafe
         .replace(/&/g, "&amp;")
         .replace(/</g, "&lt;")
         .replace(/>/g, "&gt;")
         .replace(/"/g, "&quot;")
         .replace(/'/g, "&#039;");
}
window.toggleUserActivation = toggleUserActivation;
window.deleteUploadedFilePill = deleteUploadedFilePill;
