document.addEventListener('DOMContentLoaded', function() {
    document.querySelectorAll('.add-to-favorites').forEach(button => {
        button.addEventListener('click', function() {
            const productType = this.dataset.productType;
            const productId = this.dataset.productId;
            addToFavorites(productType, productId);
        });
    });

    async function addToFavorites(productType, productId) {
        try {
            const response = await fetch('/add_to_favorites', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': document.querySelector('input[name="csrf_token"]').value
                },
                body: JSON.stringify({ product_type: productType, product_id: productId })
            });

            const data = await response.json();
            if (data.success) {
                alert('收藏成功');
            } else {
                alert(data.message || '收藏失败');
            }
        } catch (error) {
            console.error('Error:', error);
            alert('操作失败，请重试');
        }
    }
}); 