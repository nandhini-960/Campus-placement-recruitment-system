// Common utility functions for all pages

class CampusPlacementSystem {
    constructor() {
        this.initializeComponents();
        this.setupEventListeners();
        this.checkLoginStatus();
    }

    initializeComponents() {
        // Initialize tooltips
        if (typeof bootstrap !== 'undefined') {
            const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
            tooltipTriggerList.map(function (tooltipTriggerEl) {
                return new bootstrap.Tooltip(tooltipTriggerEl);
            });
        }

        // Initialize popovers
        const popoverTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="popover"]'));
        popoverTriggerList.map(function (popoverTriggerEl) {
            return new bootstrap.Popover(popoverTriggerEl);
        });

        // Set current year in footer
        const yearElements = document.querySelectorAll('.current-year');
        if (yearElements.length > 0) {
            const currentYear = new Date().getFullYear();
            yearElements.forEach(el => {
                el.textContent = currentYear;
            });
        }
    }

    setupEventListeners() {
        // Handle form submissions with validation
        document.querySelectorAll('form').forEach(form => {
            form.addEventListener('submit', this.validateForm.bind(this));
        });

        // Handle file upload previews
        document.querySelectorAll('input[type="file"]').forEach(input => {
            input.addEventListener('change', this.previewFile.bind(this));
        });

        // Handle password toggle
        document.querySelectorAll('.toggle-password').forEach(button => {
            button.addEventListener('click', this.togglePasswordVisibility.bind(this));
        });

        // Handle logout confirmation
        const logoutLinks = document.querySelectorAll('a[href*="logout"]');
        logoutLinks.forEach(link => {
            link.addEventListener('click', this.confirmLogout.bind(this));
        });
    }

    checkLoginStatus() {
        // Check if user is logged in and update UI
        const user = this.getCurrentUser();
        if (user) {
            this.updateUserUI(user);
        }
    }

    getCurrentUser() {
        // Try to get user from session storage
        const userData = sessionStorage.getItem('current_user');
        if (userData) {
            return JSON.parse(userData);
        }
        return null;
    }

    updateUserUI(user) {
        // Update UI elements with user data
        const userElements = document.querySelectorAll('.user-name, .user-role');
        userElements.forEach(el => {
            if (el.classList.contains('user-name')) {
                el.textContent = user.name;
            }
            if (el.classList.contains('user-role')) {
                el.textContent = user.position;
            }
        });
    }

    validateForm(event) {
        const form = event.target;
        const requiredFields = form.querySelectorAll('[required]');
        let isValid = true;
        const errors = [];

        requiredFields.forEach(field => {
            if (!field.value.trim()) {
                isValid = false;
                this.highlightError(field, 'This field is required');
                errors.push(`${field.name} is required`);
            } else {
                this.removeError(field);
                
                // Validate email format
                if (field.type === 'email' && field.value) {
                    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
                    if (!emailRegex.test(field.value)) {
                        isValid = false;
                        this.highlightError(field, 'Please enter a valid email address');
                        errors.push('Invalid email format');
                    }
                }

                // Validate phone number
                if (field.type === 'tel' && field.value) {
                    const phoneRegex = /^[+]?[0-9\s\-()]{10,}$/;
                    if (!phoneRegex.test(field.value.replace(/\s/g, ''))) {
                        isValid = false;
                        this.highlightError(field, 'Please enter a valid phone number');
                        errors.push('Invalid phone number');
                    }
                }

                // Validate password strength
                if (field.type === 'password' && field.value) {
                    if (field.value.length < 8) {
                        isValid = false;
                        this.highlightError(field, 'Password must be at least 8 characters long');
                        errors.push('Password too short');
                    }
                }
            }
        });

        // Validate password confirmation
        const password = form.querySelector('#password');
        const confirmPassword = form.querySelector('#confirm_password');
        if (password && confirmPassword && password.value !== confirmPassword.value) {
            isValid = false;
            this.highlightError(confirmPassword, 'Passwords do not match');
            errors.push('Passwords do not match');
        }

        if (!isValid) {
            event.preventDefault();
            this.showAlert('Please fix the errors in the form', 'danger');
            return false;
        }

        return true;
    }

    highlightError(field, message) {
        field.classList.add('is-invalid');
        
        let feedback = field.nextElementSibling;
        if (!feedback || !feedback.classList.contains('invalid-feedback')) {
            feedback = document.createElement('div');
            feedback.className = 'invalid-feedback';
            field.parentNode.insertBefore(feedback, field.nextSibling);
        }
        feedback.textContent = message;
    }

    removeError(field) {
        field.classList.remove('is-invalid');
        const feedback = field.nextElementSibling;
        if (feedback && feedback.classList.contains('invalid-feedback')) {
            feedback.remove();
        }
    }

    previewFile(event) {
        const input = event.target;
        const file = input.files[0];
        const previewId = input.getAttribute('data-preview');
        
        if (!previewId || !file) return;

        const preview = document.getElementById(previewId);
        if (!preview) return;

        // For images
        if (file.type.startsWith('image/')) {
            const reader = new FileReader();
            reader.onload = function(e) {
                preview.src = e.target.result;
                preview.style.display = 'block';
            }
            reader.readAsDataURL(file);
        }
        // For PDFs
        else if (file.type === 'application/pdf') {
            preview.innerHTML = `
                <div class="alert alert-info">
                    <i class="fas fa-file-pdf fa-2x text-danger"></i>
                    <p class="mb-0 mt-2">${file.name}</p>
                    <small>${(file.size / 1024 / 1024).toFixed(2)} MB</small>
                </div>
            `;
        }
        // For other files
        else {
            preview.innerHTML = `
                <div class="alert alert-warning">
                    <i class="fas fa-file fa-2x"></i>
                    <p class="mb-0 mt-2">${file.name}</p>
                    <small>${(file.size / 1024 / 1024).toFixed(2)} MB</small>
                </div>
            `;
        }
    }

    togglePasswordVisibility(event) {
        const button = event.target.closest('.toggle-password');
        const input = button.previousElementSibling;
        const icon = button.querySelector('i');
        
        if (input.type === 'password') {
            input.type = 'text';
            icon.classList.remove('fa-eye');
            icon.classList.add('fa-eye-slash');
        } else {
            input.type = 'password';
            icon.classList.remove('fa-eye-slash');
            icon.classList.add('fa-eye');
        }
    }

    confirmLogout(event) {
        if (!confirm('Are you sure you want to logout?')) {
            event.preventDefault();
        }
    }

    showAlert(message, type = 'info', duration = 5000) {
        // Remove existing alerts
        const existingAlerts = document.querySelectorAll('.global-alert');
        existingAlerts.forEach(alert => alert.remove());

        // Create alert
        const alert = document.createElement('div');
        alert.className = `global-alert alert alert-${type} alert-dismissible fade show`;
        alert.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            z-index: 99999;
            min-width: 300px;
            max-width: 500px;
            animation: slideIn 0.3s;
        `;
        
        alert.innerHTML = `
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
        `;

        document.body.appendChild(alert);

        // Auto dismiss
        if (duration > 0) {
            setTimeout(() => {
                if (alert.parentNode) {
                    alert.remove();
                }
            }, duration);
        }

        // Add CSS for animation
        if (!document.querySelector('#alert-animation')) {
            const style = document.createElement('style');
            style.id = 'alert-animation';
            style.textContent = `
                @keyframes slideIn {
                    from {
                        transform: translateX(100%);
                        opacity: 0;
                    }
                    to {
                        transform: translateX(0);
                        opacity: 1;
                    }
                }
            `;
            document.head.appendChild(style);
        }
    }

    showLoading(show = true, message = 'Processing...') {
        if (show) {
            // Remove existing loading
            this.hideLoading();
            
            const loading = document.createElement('div');
            loading.id = 'global-loading';
            loading.style.cssText = `
                position: fixed;
                top: 0;
                left: 0;
                width: 100%;
                height: 100%;
                background: rgba(0,0,0,0.5);
                display: flex;
                align-items: center;
                justify-content: center;
                z-index: 999999;
            `;
            
            loading.innerHTML = `
                <div class="spinner-container text-center">
                    <div class="spinner-border text-primary" role="status" style="width: 3rem; height: 3rem;">
                        <span class="visually-hidden">Loading...</span>
                    </div>
                    <div class="text-white mt-3">${message}</div>
                </div>
            `;
            
            document.body.appendChild(loading);
        } else {
            this.hideLoading();
        }
    }

    hideLoading() {
        const loading = document.getElementById('global-loading');
        if (loading) {
            loading.remove();
        }
    }

    // AJAX helper functions
    async ajaxRequest(url, method = 'GET', data = null) {
        this.showLoading(true);
        
        try {
            const options = {
                method: method,
                headers: {
                    'Content-Type': 'application/json',
                    'X-Requested-With': 'XMLHttpRequest'
                }
            };

            if (data && (method === 'POST' || method === 'PUT')) {
                options.body = JSON.stringify(data);
            }

            const response = await fetch(url, options);
            
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }

            const result = await response.json();
            this.showLoading(false);
            return result;

        } catch (error) {
            this.showLoading(false);
            this.showAlert(`Error: ${error.message}`, 'danger');
            console.error('AJAX Error:', error);
            throw error;
        }
    }

    // File upload helper
    async uploadFile(url, file, additionalData = {}) {
        this.showLoading(true, 'Uploading file...');
        
        try {
            const formData = new FormData();
            formData.append('file', file);
            
            for (const key in additionalData) {
                formData.append(key, additionalData[key]);
            }

            const response = await fetch(url, {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                throw new Error(`Upload failed! status: ${response.status}`);
            }

            const result = await response.json();
            this.showLoading(false);
            return result;

        } catch (error) {
            this.showLoading(false);
            this.showAlert(`Upload failed: ${error.message}`, 'danger');
            console.error('Upload Error:', error);
            throw error;
        }
    }

    // Notification system
    checkNotifications() {
        const user = this.getCurrentUser();
        if (!user) return;

        // Simulated notification check
        setInterval(() => {
            // In real implementation, this would be an AJAX call
            const hasNew = Math.random() > 0.5;
            if (hasNew) {
                this.updateNotificationBadge();
            }
        }, 30000); // Check every 30 seconds
    }

    updateNotificationBadge(count = null) {
        const badge = document.querySelector('.notification-badge');
        if (badge) {
            if (count === null) {
                // Get count from server
                fetch('/api/notifications/count')
                    .then(response => response.json())
                    .then(data => {
                        if (data.count > 0) {
                            badge.textContent = data.count;
                            badge.style.display = 'block';
                        } else {
                            badge.style.display = 'none';
                        }
                    });
            } else if (count > 0) {
                badge.textContent = count;
                badge.style.display = 'block';
            } else {
                badge.style.display = 'none';
            }
        }
    }

    // Export data to Excel/PDF
    exportData(type, data, filename = 'export') {
        if (type === 'excel') {
            this.exportToExcel(data, filename);
        } else if (type === 'pdf') {
            this.exportToPDF(data, filename);
        }
    }

    exportToExcel(data, filename) {
        // Convert data to CSV
        const csv = this.convertToCSV(data);
        const blob = new Blob([csv], { type: 'text/csv' });
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `${filename}.csv`;
        a.click();
        window.URL.revokeObjectURL(url);
    }

    convertToCSV(data) {
        if (!Array.isArray(data) || data.length === 0) return '';
        
        const headers = Object.keys(data[0]);
        const rows = data.map(row => 
            headers.map(header => 
                JSON.stringify(row[header] || '')
            ).join(',')
        );
        
        return [headers.join(','), ...rows].join('\n');
    }

    // Session management
    extendSession() {
        // Reset session timeout
        clearTimeout(this.sessionTimer);
        this.sessionTimer = setTimeout(() => {
            this.showAlert('Your session will expire in 5 minutes', 'warning');
        }, 25 * 60 * 1000); // Warn after 25 minutes

        clearTimeout(this.logoutTimer);
        this.logoutTimer = setTimeout(() => {
            this.showAlert('Session expired. Redirecting to login...', 'danger');
            setTimeout(() => {
                window.location.href = '/logout';
            }, 3000);
        }, 30 * 60 * 1000); // Logout after 30 minutes
    }

    // Initialize when DOM is loaded
    static init() {
        document.addEventListener('DOMContentLoaded', () => {
            window.CPSystem = new CampusPlacementSystem();
        });
    }
}

// Initialize the system
CampusPlacementSystem.init();

// Global helper functions
function formatDate(date) {
    if (!date) return '';
    
    const d = new Date(date);
    return d.toLocaleDateString('en-IN', {
        day: '2-digit',
        month: 'short',
        year: 'numeric'
    });
}

function formatDateTime(date) {
    if (!date) return '';
    
    const d = new Date(date);
    return d.toLocaleDateString('en-IN', {
        day: '2-digit',
        month: 'short',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
    });
}

function formatCurrency(amount) {
    if (!amount) return '';
    
    const num = parseFloat(amount);
    if (isNaN(num)) return amount;
    
    return new Intl.NumberFormat('en-IN', {
        style: 'currency',
        currency: 'INR',
        maximumFractionDigits: 0
    }).format(num);
}

function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

function throttle(func, limit) {
    let inThrottle;
    return function() {
        const args = arguments;
        const context = this;
        if (!inThrottle) {
            func.apply(context, args);
            inThrottle = true;
            setTimeout(() => inThrottle = false, limit);
        }
    };
}

// Add these functions to window for global access
window.formatDate = formatDate;
window.formatDateTime = formatDateTime;
window.formatCurrency = formatCurrency;
window.debounce = debounce;
window.throttle = throttle;