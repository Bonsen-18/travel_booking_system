# Traveler - 在线旅游预订系统

<div align="center">

![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)
![Flask](https://img.shields.io/badge/Flask-2.0.1-green.svg)
![MySQL](https://img.shields.io/badge/MySQL-8.0-orange.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

一个功能完整的在线旅游预订系统，支持酒店、机票和景点预订

[功能特性](#功能特性) • [快速开始](#快速开始) • [项目结构](#项目结构) • [技术栈](#技术栈)

</div>

---

## 📖 项目简介

Traveler 是一个基于 Flask 框架开发的在线旅游预订系统，为用户提供便捷的酒店、机票和景点预订服务。系统集成了用户管理、订单管理、支付系统、积分系统、推荐算法等核心功能，并提供了完善的管理员后台管理系统。

## ✨ 功能特性

### 用户功能
- 🔐 **用户认证系统**
  - 用户注册/登录
  - 密码找回
  - 用户信息管理
  - 安全密码加密存储

- 🏨 **酒店预订**
  - 酒店搜索与筛选
  - 酒店详情查看
  - 在线预订（选择入住/退房日期、房间数量、特殊要求）
  - 酒店评论与评分

- ✈️ **机票预订**
  - 航班搜索
  - 航班信息查看
  - 在线预订（选择日期、乘客数量）
  - 座位可用性检查

- 🎯 **景点预订**
  - 景点浏览与搜索
  - 景点详情查看（开放时间、设施、位置等）
  - 在线预订
  - 景点评论与评分

- 💰 **积分系统**
  - 积分获取（预订、评论等）
  - 积分兑换
  - 积分规则查看
  - 积分历史记录

- ❤️ **收藏功能**
  - 收藏酒店/景点/航班
  - 收藏列表管理

- 📍 **地图功能**
  - 景点位置展示
  - 交互式地图

- 🔍 **智能搜索**
  - 多类型搜索（酒店/机票/景点）
  - 关键词搜索
  - 搜索结果筛选

- 🤖 **智能推荐**
  - 基于机器学习的个性化推荐
  - 相似景点/酒店推荐

- 💳 **支付系统**
  - 多种支付方式（支付宝、微信、银联）
  - 订单支付
  - 支付状态管理

- 📋 **订单管理**
  - 订单查看
  - 订单状态跟踪
  - 订单取消

### 管理员功能
- 📊 **数据看板**
  - 系统统计信息
  - 订单数据分析

- 🏢 **酒店管理**
  - 添加/编辑/删除酒店
  - 酒店信息管理

- ✈️ **航班管理**
  - 添加/编辑/删除航班
  - 航班信息管理

- 🎯 **景点管理**
  - 添加/编辑/删除景点
  - 景点信息管理（开放时间、设施、图片等）

- 💬 **评论管理**
  - 评论审核
  - 评论删除

## 🛠️ 技术栈

### 后端
- **Flask 2.0.1** - Python Web 框架
- **SQLAlchemy 1.4.23** - ORM 数据库操作
- **Flask-Login 0.5.0** - 用户认证管理
- **Flask-WTF 0.15.1** - 表单处理和 CSRF 保护
- **Flask-Migrate 3.1.0** - 数据库迁移
- **PyMySQL 1.0.2** - MySQL 数据库驱动
- **scikit-learn 1.0.2** - 机器学习推荐算法
- **numpy 1.22.4** - 数值计算

### 前端
- **HTML5/CSS3** - 页面结构和样式
- **JavaScript** - 交互功能
- **Jinja2** - 模板引擎

### 数据库
- **MySQL 8.0** - 关系型数据库

## 📁 项目结构

```
Travel_Booking_System/
├── app.py                  # 主应用文件
├── ad_app.py              # 管理员应用文件
├── requirements.txt       # Python 依赖包
├── MySQL建表脚本.sql      # 数据库建表脚本
├── static/                # 静态资源
│   ├── images/           # 图片资源
│   ├── js/               # JavaScript 文件
│   │   ├── auth.js       # 认证相关
│   │   ├── favorites.js  # 收藏功能
│   │   ├── map.js        # 地图功能
│   │   └── settings.js   # 设置功能
│   └── styles/           # CSS 样式文件
│       ├── base/         # 基础样式
│       ├── components/   # 组件样式
│       ├── pages/        # 页面样式
│       └── utils/        # 工具样式
├── templates/             # HTML 模板
│   ├── admin/            # 管理员页面
│   ├── components/       # 组件模板
│   ├── partials/         # 部分模板
│   └── *.html           # 页面模板
├── docs & notes/         # 项目文档
│   ├── Traveler - 在线旅游预订系统项目汇报.pptx
│   ├── Traveler-用户使用手册.docx
│   └── Traveler-课程报告.docx
└── scripts/              # 脚本文件
```

## 🚀 快速开始

### 环境要求

- Python 3.8+
- MySQL 8.0+
- pip

### 安装步骤

1. **克隆项目**
```bash
git clone https://gitee.com/your-username/Travel_Booking_System.git
# 或
git clone https://github.com/your-username/Travel_Booking_System.git

cd Travel_Booking_System
```

2. **创建虚拟环境（推荐）**
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Linux/Mac
python3 -m venv venv
source venv/bin/activate
```

3. **安装依赖**
```bash
pip install -r requirements.txt
```

4. **配置数据库**

   - 创建 MySQL 数据库
   ```sql
   CREATE DATABASE awp CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```

   - 执行建表脚本
   ```bash
   mysql -u root -p awp < MySQL建表脚本.sql
   ```

5. **配置应用**

   编辑 `app.py` 和 `ad_app.py` 中的数据库连接配置：
   ```python
   SQLALCHEMY_DATABASE_URI='mysql+pymysql://用户名:密码@localhost/awp?charset=utf8mb4'
   ```

6. **运行应用**
```bash
python app.py
```

7. **访问应用**

   - 用户端：http://localhost:5000
   - 管理员端：http://localhost:5000/admin/login

## 📝 使用说明

### 用户端

1. **注册/登录**
   - 访问首页，点击"注册"创建新账户
   - 或使用已有账户登录

2. **搜索与预订**
   - 在首页搜索框输入关键词搜索酒店/机票/景点
   - 浏览搜索结果，点击查看详情
   - 选择日期、数量等信息进行预订
   - 完成支付

3. **管理订单**
   - 进入"我的订单"查看所有订单
   - 可以取消未支付的订单

4. **积分系统**
   - 预订和评论可获得积分
   - 在"积分中心"查看积分和使用规则
   - 使用积分兑换优惠

### 管理员端

1. **登录管理后台**
   - 访问 `/admin/login`
   - 使用管理员账户登录

2. **管理内容**
   - 在数据看板查看系统统计
   - 管理酒店、航班、景点信息
   - 审核用户评论

## 🔧 配置说明

### 数据库配置

在 `app.py` 中修改数据库连接字符串：
```python
SQLALCHEMY_DATABASE_URI='mysql+pymysql://用户名:密码@主机:端口/数据库名?charset=utf8mb4'
```

### 安全配置

生产环境请修改 `SECRET_KEY`：
```python
SECRET_KEY='your-secret-key-here'
```

## 📄 许可证

本项目采用 MIT 许可证 

## 🙏 致谢

- Flask 社区
- 所有贡献者

## 📮 联系方式

如有问题或建议，请通过以下方式联系：

- 提交 Issue
- 发送邮件1598379085@qq.com

---

<div align="center">

**如果这个项目对你有帮助，请给一个 ⭐ Star！**

Made with ❤️ by Traveler Team

</div>

