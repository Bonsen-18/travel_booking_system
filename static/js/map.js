// 全局变量
let map = null;
let localSearch = null;
let currentMarkers = [];
let routeSearch = null;
let trafficLayer = null;
let is3D = false;
let currentKeyword = ''; // 用于存储当前搜索的关键词

// 初始化地图
function initMap() {
    console.log('开始初始化地图...');
    
    const mapElement = document.getElementById('map');
    if (!mapElement) {
        console.error('地图容器未找到，等待DOM加载...');
        setTimeout(initMap, 100);
        return;
    }

    try {
        // 创建地图实例前先清空容器
        mapElement.innerHTML = '';
        
        // 创建地图实例
        map = new BMapGL.Map('map', {
            enableMapClick: true,
            displayOptions: {
                building: true
            }
        });
        console.log('地图实例创建成功');

        // 设置中心点和缩放级别
        const centerPoint = new BMapGL.Point(
            window.MAP_CONFIG.defaultCenter.lng,
            window.MAP_CONFIG.defaultCenter.lat
        );
        
        map.centerAndZoom(centerPoint, window.MAP_CONFIG.defaultZoom);
        console.log('地图视图设置成功');
        
        // 启用滚轮缩放
        map.enableScrollWheelZoom();
        
        // 添加基本控件
        map.addControl(new BMapGL.ScaleControl());
        map.addControl(new BMapGL.ZoomControl());
        
        // 检查地图是否正确渲染
        setTimeout(() => {
            if (mapElement.querySelector('canvas')) {
                console.log('地图渲染成功');
            } else {
                console.error('地图未正确渲染，尝试重新初始化...');
                initMap();
            }
        }, 1000);

        // 初始化搜索服务
        initLocalSearch();
        
        // 绑定事件
        bindSearchEvents();
        
        // 显示初始数据
        showProducts('all');
        
        console.log('地图初始化完成');
        
    } catch (e) {
        console.error('地图初始化失败:', e);
        console.error('错误详情:', e.stack);
        // 增加重试次数限制
        if (window.retryCount < 3) {
            window.retryCount++;
            setTimeout(initMap, 5000);
        } else {
            alert('地图加载失败，请检查网络连接或稍后重试。');
        }
    }
}

// 初始化本地搜索
function initLocalSearch() {
    localSearch = new BMapGL.LocalSearch(map, {
        renderOptions: { 
            map: null,
            autoViewport: false
        },
        pageCapacity: 10,
        onSearchComplete: function(results) {
            if (localSearch.getStatus() == BMAP_STATUS_SUCCESS) {
                // 清除现有标记
                clearMarkers();
                
                // 获取所有搜索结果
                const allPois = [];
                for (let i = 0; i < results.getCurrentNumPois(); i++) {
                    allPois.push(results.getPoi(i));
                }
                
                // 按相关度排序并只取前三个结果
                const sortedPois = allPois.sort((a, b) => b.relevance - a.relevance).slice(0, 3);
                
                // 为每个POI添加标记
                sortedPois.forEach((poi, index) => {
                    addSearchMarker(poi, index);
                });
                
                // 显示自定义搜索结果列表
                showSearchResults(sortedPois);
                
                // 调整地图视野以包含所有标记
                if (sortedPois.length > 0) {
                    const points = sortedPois.map(poi => poi.point);
                    map.setViewport(points, {
                        margins: [50, 50, 50, 50]
                    });
                }
                
                // 显示搜索结果容器
                const searchResultsContainer = document.getElementById('searchResults');
                searchResultsContainer.classList.add('visible');
            } else {
                console.log('搜索无结果或发生错误');
                clearMarkers();
                const searchResultsContainer = document.getElementById('searchResults');
                searchResultsContainer.classList.remove('visible');
            }
        }
    });
}

// 处理搜索
// 修改处理搜索函数
function handleSearch(keyword) {
    if (!keyword.trim()) return;
    
    // 切换到搜索模式
    const mapSidebar = document.querySelector('.map-sidebar');
    mapSidebar.classList.add('search-mode');
    
    // 自动折叠产品区域
    const productsSection = document.getElementById('productsSection');
    const productsHeader = productsSection.parentElement.querySelector('.section-header');
    productsSection.classList.add('collapsed');
    productsHeader.classList.add('collapsed');
    productsSection.style.maxHeight = '0';
    
    // 保存折叠状态
    localStorage.setItem('productsSection-collapsed', 'true');
    
    // 执行搜索
    localSearch.search(keyword);
    currentKeyword = keyword;
}

// 切换搜索按钮和重置按钮
function toggleSearchResetButton(isSearchCompleted) {
    const searchButton = document.querySelector('.search-button');
    if (isSearchCompleted) {
        searchButton.textContent = '重置';
        searchButton.classList.add('reset-button');
        searchButton.onclick = resetMap;
    } else {
        searchButton.textContent = '搜索';
        searchButton.classList.remove('reset-button');
        searchButton.onclick = handleSearchClick;
    }
}

// 搜索按钮点击事件处理
function handleSearchClick() {
    const searchInput = document.getElementById('searchInput');
    const keyword = searchInput.value;
    handleSearch(keyword);
}

// 绑定搜索事件
function bindSearchEvents() {
    const searchInput = document.getElementById('searchInput');
    const searchButton = document.querySelector('.search-button');
    const searchResults = document.getElementById('searchResults');

    searchButton.onclick = handleSearchClick;

    searchInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') {
            const keyword = searchInput.value;
            handleSearch(keyword);
        }
    });

    searchInput.addEventListener('focus', () => {
        if (searchResults.innerHTML) {
            searchResults.classList.add('visible');
        }
    });

    document.addEventListener('click', (e) => {
        if (!searchInput.contains(e.target) && !searchResults.contains(e.target)) {
            searchResults.classList.remove('visible');
        }
    });
}

// 初始化产品按钮事件
function initProductButtons() {
    const buttons = document.querySelectorAll('.product-btn');
    buttons.forEach(button => {
        button.addEventListener('click', () => {
            // 移除其他按钮的active类
            buttons.forEach(btn => btn.classList.remove('active'));
            // 添加当前按钮的active类
            button.classList.add('active');
            
            // 保存搜索结果的可见状态
            const searchResultsContainer = document.getElementById('searchResults');
            const isSearchVisible = searchResultsContainer.classList.contains('visible');
            
            // 显示对应类型的产品
            showProducts(button.dataset.type);
            
            // 恢复搜索结果的可见状态
            if (isSearchVisible) {
                searchResultsContainer.classList.add('visible');
            }
        });
    });
}

// 显示产品标记
function showProducts(type = 'all') {
    console.log('显示产品:', type);
    console.log('可用数据:', window.MAP_DATA);

    if (!window.MAP_DATA || !Array.isArray(window.MAP_DATA)) {
        console.error('MAP_DATA 不是有效的数组');
        return;
    }

    // 清除现有标记
    clearMarkers();

    // 根据类型筛选数据
    const products = window.MAP_DATA.filter(item => {
        if (type === 'all') return true;
        return item.type === type;
    });

    console.log('筛选后的产品:', products);

    // 添加新标记
    products.forEach(product => {
        try {
            if (!Array.isArray(product.location) || product.location.length !== 2) {
                console.error('无效的位置数据:', product);
                return;
            }

            const [lng, lat] = product.location;
            console.log(`添加标记: ${product.name}, 位置: ${lng},${lat}`);
            
            const point = new BMapGL.Point(lng, lat);
            const marker = new BMapGL.Marker(point);
            
            // 创建信息窗口
            const content = `
                <div class="map-info-window">
                    <h3>${product.name || '未命名'}</h3>
                    <p>${product.description || '暂无描述'}</p>
                    <p class="price">￥${product.price || 0}</p>
                    ${product.image ? `<img src="${product.image}" alt="${product.name}" style="max-width:200px;">` : ''}
                </div>
            `;
            
            const infoWindow = new BMapGL.InfoWindow(content, {
                width: 300,
                height: product.image ? 200 : 120,
                title: product.name
            });
            
            marker.addEventListener('click', () => {
                map.openInfoWindow(infoWindow, point);
            });
            
            map.addOverlay(marker);
            currentMarkers.push(marker);
            
        } catch (e) {
            console.error('添加标记失败:', e);
            console.error('产品数据:', product);
        }
    });

    // 更新产品列表
    updateProductList(products);
}

// 更新产品列表
function updateProductList(products) {
    const productList = document.getElementById('productList');
    
    if (!products.length) {
        productList.innerHTML = '<div class="no-results">没有找到相关产品</div>';
        return;
    }

    productList.innerHTML = products.map(product => `
        <div class="product-card" onclick="focusLocation(${product.location[0]}, ${product.location[1]})">
            ${product.image ? `<img src="${product.image}" alt="${product.name}" class="product-image">` : ''}
            <h3>${product.name}</h3>
            <span class="product-type">${product.type === 'hotel' ? '酒店' : '景点'}</span>
            <p class="product-price">￥${product.price}</p>
            <p class="product-desc">${product.description || ''}</p>
        </div>
    `).join('');
}

document.addEventListener('DOMContentLoaded', function() {
    // 初始化产品按钮
    initProductButtons();
});

// 显示搜索结果
// 修改显示搜索结果函数
function showSearchResults(results) {
    const mapSidebar = document.querySelector('.map-sidebar');
    const searchResultsList = document.querySelector('.search-results-list');
    const searchResultTemplate = document.getElementById('searchResultTemplate');
    
    // 切换到搜索模式
    mapSidebar.classList.add('search-mode');
    
    // 自动展开搜索结果区域
    const searchResultsSection = document.getElementById('searchResultsList');
    const searchResultsHeader = searchResultsSection.parentElement.querySelector('.section-header');
    searchResultsSection.classList.remove('collapsed');
    searchResultsHeader.classList.remove('collapsed');
    searchResultsSection.style.maxHeight = '1000px'; // 设置一个足够大的值
    
    if (!results || results.length === 0) {
        searchResultsList.innerHTML = '<div class="no-results">没有找到相关结果</div>';
        return;
    }

    // 清空现有结果
    searchResultsList.innerHTML = '';
    
    // 使用模板添加搜索结果
    results.slice(0, 3).forEach((poi, index) => {
        const resultCard = searchResultTemplate.content.cloneNode(true);
        const card = resultCard.querySelector('.search-result-card');
        
        // 填充数据
        card.querySelector('.result-title').textContent = poi.title;
        card.querySelector('.result-address').textContent = poi.address;
        card.querySelector('.result-distance').textContent = 
            `${Math.round(map.getDistance(poi.point, map.getCenter()))}米`;
        
        // 添加点击事件
        card.addEventListener('click', (e) => {
            if (!e.target.classList.contains('nav-btn')) {
                focusLocation(poi.point.lng, poi.point.lat);
            }
        });
        
        // 添加导航按钮事件
        card.querySelector('.nav-btn').addEventListener('click', (e) => {
            e.stopPropagation();
            planRoute(poi.point.lng, poi.point.lat, poi.title);
        });
        
        searchResultsList.appendChild(card);
    });

    // 切换到重置按钮
    toggleSearchResetButton(true);
}

// 添加搜索结果标记
function addSearchMarker(poi, index) {
    const point = poi.point;
    
    // 创建标记（不可见）
    const marker = new BMapGL.Marker(point, {
        enableDragging: false,
        isTop: true,
        icon: new BMapGL.Icon(
            'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7', // 透明图片
            new BMapGL.Size(1, 1)
        )
    });
    
    // 创建标签
    const label = new BMapGL.Label(index + 1, {
        offset: new BMapGL.Size(-20, -20)  // 调整标签位置
    });
    
    // 设置标签样式
    label.setStyle({
        color: '#fff',
        backgroundColor: '#ff4d4f',
        border: 'none',
        padding: '8px 16px',
        borderRadius: '50%',
        fontSize: '16px',
        fontWeight: 'bold',
        boxShadow: '0 2px 6px rgba(0,0,0,0.2)',
        cursor: 'pointer'
    });
    
    // 将标签添加到标记
    marker.setLabel(label);
    
    // 创建信息窗口
    const template = document.getElementById('infoWindowTemplate');
    const infoContent = template.content.cloneNode(true);
    infoContent.querySelector('.info-title').textContent = poi.title;
    infoContent.querySelector('.info-address').textContent = poi.address;
    
    const infoWindow = new BMapGL.InfoWindow(infoContent.querySelector('.map-info-window').outerHTML, {
        width: 300,
        height: 120,
        title: poi.title,
        enableAutoPan: true
    });
    
    // 添加点击事件
    marker.addEventListener('click', () => {
        map.openInfoWindow(infoWindow, point);
    });
    
    // 添加到地图和标记数组
    map.addOverlay(marker);
    currentMarkers.push(marker);
}

// 清除地图标记
function clearMarkers() {
    if (currentMarkers.length > 0) {
        currentMarkers.forEach(marker => map.removeOverlay(marker));
        currentMarkers = [];
    }
}

// 定位到指定位置
function focusLocation(lng, lat) {
    const point = new BMapGL.Point(lng, lat);
    map.centerAndZoom(point, 15);
}

// 规划路线
function planRoute(lng, lat, title) {
    if (!routeSearch) {
        routeSearch = new BMapGL.DrivingRoute(map, {
            renderOptions: {
                map: map,
                autoViewport: true
            }
        });
    }
    
    // 获取当前位置作为起点
    const geolocation = new BMapGL.Geolocation();
    geolocation.getCurrentPosition(function(r) {
        if (this.getStatus() == BMAP_STATUS_SUCCESS) {
            const start = r.point;
            const end = new BMapGL.Point(lng, lat);
            routeSearch.search(start, end);
        }
    });
}

// 重置地图
function resetMap() {
    // 清除搜索结果
    localSearch.clearResults();
    
    // 切换回产品模式
    const mapSidebar = document.querySelector('.map-sidebar');
    mapSidebar.classList.remove('search-mode');
    
    // 重置地图视图
    const centerPoint = new BMapGL.Point(
        window.MAP_CONFIG.defaultCenter.lng,
        window.MAP_CONFIG.defaultCenter.lat
    );
    map.centerAndZoom(centerPoint, window.MAP_CONFIG.defaultZoom);

    // 显示所有产品
    showProducts('all');

    // 清空搜索框
    const searchInput = document.getElementById('searchInput');
    searchInput.value = '';

    // 切换回搜索按钮
    toggleSearchResetButton(false);
}

// 修改切换区域的折叠状态函数
function toggleSection(sectionId) {
    const section = document.getElementById(sectionId);
    const header = section.parentElement.querySelector('.section-header');
    const content = section.querySelector('.product-list, .search-results-list');
    const productButtons = section.querySelector('.my-products-buttons');
    
    // 切换折叠状态
    if (section.classList.contains('collapsed')) {
        // 展开
        section.classList.remove('collapsed');
        header.classList.remove('collapsed');
        
        // 计算实际需要的高度
        let totalHeight = content.scrollHeight;
        
        // 如果是产品区域，需要加上按钮组的高度
        if (productButtons) {
            totalHeight += productButtons.offsetHeight;
        }
        
        // 设置最大高度为计算出的实际高度
        section.style.maxHeight = `${totalHeight}px`;
    } else {
        // 折叠
        section.classList.add('collapsed');
        header.classList.add('collapsed');
        section.style.maxHeight = '0';
    }
    
    // 保存状态到 localStorage
    localStorage.setItem(`${sectionId}-collapsed`, section.classList.contains('collapsed'));
}

// 初始化折叠状态
// 修改初始化折叠状态函数
function initCollapsibleSections() {
    const sections = ['productsSection', 'searchResultsList'];
    sections.forEach(sectionId => {
        const section = document.getElementById(sectionId);
        const header = section.parentElement.querySelector('.section-header');
        const content = section.querySelector('.product-list, .search-results-list');
        const productButtons = section.querySelector('.my-products-buttons');
        
        if (sectionId === 'productsSection') {
            // 产品区域默认展开
            section.classList.remove('collapsed');
            header.classList.remove('collapsed');
            
            // 计算实际需要的高度
            let totalHeight = content.scrollHeight;
            if (productButtons) {
                totalHeight += productButtons.offsetHeight;
            }
            section.style.maxHeight = `${totalHeight}px`;
            
            // 保存展开状态
            localStorage.setItem(`${sectionId}-collapsed`, 'false');
        } else {
            // 其他区域按照存储的状态处理
            const isCollapsed = localStorage.getItem(`${sectionId}-collapsed`) === 'true';
            if (isCollapsed) {
                section.classList.add('collapsed');
                header.classList.add('collapsed');
                section.style.maxHeight = '0';
            }
        }
    });
}

// 在页面加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    initCollapsibleSections();
    initProductButtons(); // 添加这一行
});

// 处理搜索时自动折叠产品区域
function handleSearch(keyword) {
    if (!keyword.trim()) return;
    
    // 自动折叠产品区域
    const productsSection = document.getElementById('productsSection');
    const productsHeader = productsSection.parentElement.querySelector('.section-header');
    productsSection.classList.add('collapsed');
    productsHeader.classList.add('collapsed');
    
    // 保存折叠状态
    localStorage.setItem('productsSection-collapsed', 'true');
    
    // 执行搜索
    localSearch.search(keyword);
}

// 显示产品列表
function showProducts(type) {
    // 从window.MAP_DATA中获取产品数据
    let products = window.MAP_DATA || [];
    
    // 根据类型筛选产品
    if (type !== 'all') {
        products = products.filter(product => product.type === type);
    }
    
    const productList = document.getElementById('productList');
    
    if (!products.length) {
        productList.innerHTML = '<div class="no-results">没有找到相关产品</div>';
        return;
    }

    // 清空现有内容
    productList.innerHTML = '';
    
    // 使用模板创建产品卡片
    products.forEach(product => {
        const template = document.getElementById('productCardTemplate');
        const productCard = template.content.cloneNode(true);
        
        // 填充数据
        const card = productCard.querySelector('.product-card');
        const img = card.querySelector('.product-image');
        const name = card.querySelector('.product-name');
        const type = card.querySelector('.product-type');
        const price = card.querySelector('.product-price');
        const desc = card.querySelector('.product-desc');
        
        // 设置图片
        if (product.image) {
            img.src = product.image.replace('/images/images/', '/images/');
            img.alt = product.name;
        } else {
            card.querySelector('.product-image-container').style.display = 'none';
        }
        
        // 设置其他信息
        name.textContent = product.name;
        type.textContent = product.type === 'hotel' ? '酒店' : '景点';
        price.textContent = `￥${product.price}`;
        desc.textContent = product.description || '暂无描述';
        
        // 添加点击事件
        card.onclick = () => focusLocation(product.location[0], product.location[1]);
        
        productList.appendChild(card);
    });
}

