document.querySelectorAll('.password-toggle').forEach(button => {
    button.textContent = '👁';
    
    button.addEventListener('click', () => {
        const input = button.previousElementSibling;
        input.type = input.type === 'password' ? 'text' : 'password';
        button.style.opacity = input.type === 'password' ? '0.5' : '1';
    });
}); 