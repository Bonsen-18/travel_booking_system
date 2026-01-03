// 设置更新函数
async function updateSetting(type, data) {
    try {
        const response = await fetch('/settings', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': document.querySelector('meta[name="csrf-token"]').content
            },
            body: JSON.stringify({ type, data })
        });

        if (!response.ok) {
            throw new Error('设置更新失败');
        }

        const result = await response.json();
        
        // 更新主题
        if (type === 'appearance' && 'dark_mode' in data) {
            document.documentElement.setAttribute('data-theme', data.dark_mode ? 'dark' : 'light');
            // 保存到 localStorage
            localStorage.setItem('theme', data.dark_mode ? 'dark' : 'light');
        }

        showMessage('设置已更新', 'success');
        return result;

    } catch (error) {
        console.error('Error:', error);
        showMessage(error.message, 'error');
        throw error;
    }
}

// 初始化设置页面
document.addEventListener('DOMContentLoaded', function() {
    // 夜间模式切换
    const darkModeToggle = document.getElementById('dark-mode-toggle');
    if (darkModeToggle) {
        darkModeToggle.addEventListener('change', async function() {
            try {
                await updateSetting('appearance', { 
                    dark_mode: this.checked 
                });
            } catch (error) {
                this.checked = !this.checked;
            }
        });
    }

    // 设置页面导航 - 只选择设置页面侧边栏的导航项
    const settingsNavItems = document.querySelectorAll('.settings-nav .nav-item');
    const sections = document.querySelectorAll('.settings-section');

    settingsNavItems.forEach(item => {
        item.addEventListener('click', (e) => {
            e.preventDefault();
            const target = item.dataset.target;
            
            // 更新导航状态
            settingsNavItems.forEach(nav => nav.classList.remove('active'));
            item.classList.add('active');
            
            // 更新section显示
            sections.forEach(section => {
                section.classList.remove('active');
                if (section.id === target) {
                    section.classList.add('active');
                }
            });
        });
    });

    // 密码修改表单处理
    const passwordForm = document.getElementById('password-form');
    if (passwordForm) {
        passwordForm.addEventListener('submit', async function(e) {
            e.preventDefault();
            const formData = new FormData(this);
            if (formData.get('new_password') !== formData.get('confirm_password')) {
                alert('两次输入的密码不一致');
                return;
            }
            try {
                await updateSetting('security', Object.fromEntries(formData));
                alert('密码修改成功！');
                this.reset();
            } catch (error) {
                // 错误已在updateSetting中处理
            }
        });
    }

    // 其他设置更新（字体大小、默认搜索、货币等）
    ['default-search', 'currency', 'font-size', 'favorites-privacy'].forEach(id => {
        const element = document.getElementById(id);
        if (element) {
            element.addEventListener('change', async function() {
                try {
                    await updateSetting('preferences', {
                        [id]: this.value
                    });
                } catch (error) {
                    // 重置为原值
                    this.value = this.getAttribute('data-original');
                }
            });
        }
    });

    // 账号注销处理
    const deactivateButton = document.getElementById('deactivate-account');
    if (deactivateButton) {
        deactivateButton.addEventListener('click', async function() {
            if (confirm('确定要注销账号吗？此操作不可逆！')) {
                if (prompt('请输入"DELETE"确认注销账号') === 'DELETE') {
                    try {
                        await updateSetting('deactivate', {});
                        alert('账号已注销，即将退出...');
                        window.location.href = '/logout';
                    } catch (error) {
                        // 错误已在updateSetting中处理
                    }
                }
            }
        });
    }

    // 显示消息提示
    function showMessage(message, type = 'info') {
        // 创建消息元素
        const messageElement = document.createElement('div');
        messageElement.className = `message message-${type}`;
        messageElement.textContent = message;

        // 添加到页面
        document.body.appendChild(messageElement);

        // 3秒后移除
        setTimeout(() => {
            messageElement.remove();
        }, 3000);
    }
});