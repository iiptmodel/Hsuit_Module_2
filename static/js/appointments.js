document.addEventListener('DOMContentLoaded', () => {
    // Appointment action handling functions
    function toggleRejectForm(id) {
        const form = document.getElementById(`reject-form-${id}`);
        form.style.display = form.style.display === 'none' ? 'block' : 'none';
    }

    function toggleChangeForm(id) {
        const form = document.getElementById(`change-form-${id}`);
        form.style.display = form.style.display === 'none' ? 'block' : 'none';
    }

    async function handleAppointmentAction(id, action) {
        const url = `/appointment/${id}/${action}`;
        const options = { method: 'POST', headers: {'Content-Type': 'application/json'} };

        if (action === 'reject') {
            const reason = document.getElementById(`reject-reason-${id}`).value.trim();
            if (!reason) {
                alert('Please provide a reason for rejection.');
                return;
            }
            options.body = JSON.stringify({ reason: reason });
        }

        try {
            const response = await fetch(url, options);
            const data = await response.json();
            if (response.ok) {
                location.reload();
            } else {
                alert('Error: ' + (data.error || 'Unknown error occurred'));
            }
        } catch (error) {
            alert('Network error: ' + error.message);
        }
    }

    async function requestChange(id) {
        const newDate = document.getElementById(`new-date-${id}`).value;
        const reason = document.getElementById(`change-reason-${id}`).value.trim();

        if (!newDate) {
            alert('Please select a new date and time.');
            return;
        }
        if (!reason) {
            alert('Please provide a reason for the change.');
            return;
        }

        try {
            const response = await fetch(`/request_appointment_change/${id}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ new_date: newDate, reason: reason })
            });
            const data = await response.json();
            if (response.ok) {
                location.reload();
            } else {
                alert('Error: ' + (data.error || 'Failed to submit change request'));
            }
        } catch (error) {
            alert('Network error: ' + error.message);
        }
    }

    // Make functions globally available for onclick handlers
    window.toggleRejectForm = toggleRejectForm;
    window.toggleChangeForm = toggleChangeForm;
    window.handleAppointmentAction = handleAppointmentAction;
    window.requestChange = requestChange;
});
