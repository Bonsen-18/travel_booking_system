# 导入必要的模块
from operator import and_, or_
from datetime import datetime, timezone
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import generate_password_hash, check_password_hash
import pickle
import json
import numpy as np
import os
from sklearn.neighbors import NearestNeighbors
from flask_cors import CORS
from flask_login import LoginManager, UserMixin, current_user, login_user, logout_user, login_required
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, EmailField, BooleanField, IntegerField, HiddenField, SelectMultipleField, DateField, TextAreaField, RadioField
from wtforms.validators import DataRequired, Email, Length, NumberRange
from flask_migrate import Migrate
from werkzeug.utils import secure_filename
from sqlalchemy import func
import random

# 应用程序配置
app = Flask(__name__, template_folder='templates', static_folder='static', static_url_path='/static')
app.jinja_env.variable_start_string = '{{'
app.jinja_env.variable_end_string = '}}'
app.config.update(
    SECRET_KEY='114514',  # 应用程序的密钥
    SQLALCHEMY_DATABASE_URI='mysql+pymysql://root:12345678@localhost/awp?charset=utf8mb4',   # 数据库连接字符串
    DEBUG=True,  # 启用调试模式
    SEND_FILE_MAX_AGE_DEFAULT=0,  # 禁用文件缓存
    SQLALCHEMY_ENGINE_OPTIONS={
        "pool_pre_ping": True,
        "pool_recycle": 300,
        "connect_args": {"charset": "utf8mb4"}
    }
)
CORS(app)  # 启用跨域资源共享
csrf = CSRFProtect(app)  # 启用CSRF保护
db = SQLAlchemy(app)  # 初始化SQLAlchemy

# 初始化 LoginManager
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'  # 设置登录视图

migrate = Migrate(app, db)  # 初始化数据库迁移

# 初始化推荐模型
recommendation_model = NearestNeighbors(n_neighbors=5, algorithm='auto')

# 数据库模型定义
class User(UserMixin, db.Model):
    __tablename__ = 'users'
    user_id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    avatar_url = db.Column(db.String(255), default='default_avatar.png')
    bio = db.Column(db.Text)
    phone = db.Column(db.String(20))
    birthday = db.Column(db.Date)
    register_date = db.Column(db.DateTime, default=datetime.utcnow)
    level = db.Column(db.String(20), default='普通会员')
    points = db.Column(db.Integer, default=0)
    
    # 添加settings关系
    settings = db.relationship('UserSettings', uselist=False, lazy=True)

    def get_id(self):
        return str(self.user_id)

@login_manager.user_loader
def load_user(user_id):
    user = db.session.get(User, int(user_id))
    
    # 如果用户存在但没有设置，创建默认设置
    if user and not user.settings:
        default_settings = UserSettings(
            user_id=user.user_id,
            dark_mode=False,
            font_size='medium',
            default_search='hotel',
            currency='CNY',
            save_history=True,
            favorites_privacy='private'
        )
        db.session.add(default_settings)
        try:
            db.session.commit()
        except:
            db.session.rollback()
    return user

class Flight(db.Model):
    __tablename__ = 'flights'
    flight_id = db.Column(db.String(32), primary_key=True)
    flight_number = db.Column(db.String(20), nullable=False)
    airline = db.Column(db.String(100))
    departure_city = db.Column(db.String(100), nullable=False)
    arrival_city = db.Column(db.String(100), nullable=False)
    departure_time = db.Column(db.DateTime, nullable=False)
    arrival_time = db.Column(db.DateTime, nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=False)
    available_seats = db.Column(db.Integer, nullable=False)
    rating = db.Column(db.Float)
    description = db.Column(db.Text)

    @property
    def duration(self):
        # 计算航班持续时间
        if self.departure_time and self.arrival_time:
            duration = self.arrival_time - self.departure_time
            hours = duration.seconds // 3600
            minutes = (duration.seconds % 3600) // 60
            return f"{hours}小时{minutes}分钟"
        return "未知"

class Hotel(db.Model):
    __tablename__ = 'hotels'
    hotel_id = db.Column(db.String(32), primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    location = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    price_per_night = db.Column(db.Numeric(10, 2), nullable=False)
    images = db.Column(db.JSON)
    rating = db.Column(db.Float)
    room_type = db.Column(db.String(50))
    amenities = db.Column(db.JSON)
    policies = db.Column(db.JSON)
    surroundings = db.Column(db.JSON)

class Attraction(db.Model):
    __tablename__ = 'attractions'
    attraction_id = db.Column(db.String(32), primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    location = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    ticket_price = db.Column(db.Numeric(10, 2), nullable=False)
    opening_hours = db.Column(db.Text)
    rating = db.Column(db.Float)
    images = db.Column(db.JSON)
    facilities = db.Column(db.JSON)
    visit_duration = db.Column(db.Integer)

# 模板过滤器
@app.template_filter('format_opening_hours')
def format_opening_hours(opening_hours_json):
    try:
        # 将 JSON 字符串解析为字典
        opening_hours = json.loads(opening_hours_json)
        
        # 定义星期的中文名称和顺序
        weekday_map = {
            'monday': '周一',
            'tuesday': '周二',
            'wednesday': '周三',
            'thursday': '周四',
            'friday': '周五',
            'saturday': '周六',
            'sunday': '周日'
        }
        weekday_order = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
        
        # 按顺序格式化开放时间
        formatted_hours = []
        for day in weekday_order:
            if day in opening_hours:
                day_name = weekday_map[day]
                hours = opening_hours[day]
                formatted_hours.append(f"{day_name}: {hours}")
        
        # 将所有开放时间合并为一个字符串
        return ' | '.join(formatted_hours)
    except (json.JSONDecodeError, TypeError) as e:
        print(f"Error formatting opening hours: {e}")
        return "暂无开放时间信息"

class Booking(db.Model):
    __tablename__ = 'bookings'
    booking_id = db.Column(db.String(32), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), nullable=False)
    product_type = db.Column(db.String(50), nullable=False)
    product_id = db.Column(db.String(32), nullable=False)  # 已修改为 String 类型
    check_in = db.Column(db.Date)
    check_out = db.Column(db.Date)
    total_price = db.Column(db.Numeric(10,2), nullable=False)
    status = db.Column(db.String(20), nullable=False)
    date = db.Column(db.Date)
    quantity = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref=db.backref('bookings', lazy=True))
    
    # 修改关系定义
    flight = db.relationship(
        'Flight',
        primaryjoin='and_(Booking.product_id == Flight.flight_id, '
                   'Booking.product_type == "航班")',
        foreign_keys=[product_id],
        uselist=False,
        viewonly=True
    )
    
    hotel = db.relationship(
        'Hotel',
        primaryjoin='and_(Booking.product_id == Hotel.hotel_id, '
                   'Booking.product_type == "酒店")',
        foreign_keys=[product_id],
        uselist=False,
        viewonly=True
    )
    
    attraction = db.relationship(
        'Attraction',
        primaryjoin='and_(Booking.product_id == Attraction.attraction_id, '
                   'Booking.product_type == "景点")',
        foreign_keys=[product_id],
        uselist=False,
        viewonly=True
    )

    @property
    def product_name(self):
        """获取产品名称"""
        try:
            if self.product_type == '航班':
                return self.flight.flight_number if self.flight else '未知航班'
            elif self.product_type == '酒店':
                return self.hotel.name if self.hotel else '未知酒店'
            elif self.product_type == '景点':
                return self.attraction.name if self.attraction else '未知景点'
            return '未知产品'
        except Exception as e:
            print(f"获取产品名称时出错: {str(e)}")
            return '未知产品'
def generate_order_number(prefix):
    """
    生成订单号
    prefix: 
        F - 航班
        H - 酒店
        A - 景点
    """
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    random_num = str(random.randint(1000, 9999))
    order_number = f"{prefix}{timestamp}{random_num}"
    return order_number  # 返回字符串格式的订单号
def __init__(self, *args, **kwargs):
        # 在创建实例时自动生成 booking_id
        if 'booking_id' not in kwargs:
            prefix = {
                '航班': 'F',
                '酒店': 'H',
                '景点': 'A'
            }.get(kwargs.get('product_type', ''), 'O')
            kwargs['booking_id'] = generate_order_number(prefix)
        super(Booking, self).__init__(*args, **kwargs)    

class Review(db.Model):
    __tablename__ = 'reviews'
    review_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), nullable=False)
    product_type = db.Column(db.String(50), nullable=False)
    product_id = db.Column(db.String(32), nullable=False)
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now(tz=timezone.utc))
    status = db.Column(db.String(20), default='待审核')
    user = db.relationship('User', backref=db.backref('reviews', lazy=True))

class Favorite(db.Model):
    __tablename__ = 'favorites'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), nullable=False)
    product_type = db.Column(db.String(50), nullable=False)  # 只接受 'hotel', 'flight', 'attraction'
    product_id = db.Column(db.String(50), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    VALID_TYPES = ['hotel', 'flight', 'attraction']

    def __init__(self, user_id, product_type, product_id):
        if product_type not in self.VALID_TYPES:
            raise ValueError(f"Invalid product type. Must be one of: {', '.join(self.VALID_TYPES)}")
        self.user_id = user_id
        self.product_type = product_type
        self.product_id = product_id

    def __repr__(self):
        return f'<Favorite {self.id}: {self.product_type} {self.product_id}>'

class PointsRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), nullable=False)
    points = db.Column(db.Integer, nullable=False)
    type = db.Column(db.String(10), nullable=False)
    description = db.Column(db.String(100), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', backref=db.backref('points_records', lazy=True))

class ExchangeItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    points = db.Column(db.Integer, nullable=False)
    image = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    stock = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class PointHistory(db.Model):
    __tablename__ = 'point_history'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), nullable=False)
    points = db.Column(db.Integer, nullable=False)
    description = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Payment(db.Model):
    __tablename__ = 'payments'
    payment_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    booking_id = db.Column(db.String(32), db.ForeignKey('bookings.booking_id'))
    amount = db.Column(db.Float, nullable=False)  # 改为 Float
    payment_date = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), nullable=False)

class UserSettings(db.Model):
    __tablename__ = 'user_settings'
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), primary_key=True)
    dark_mode = db.Column(db.Boolean, default=False)
    font_size = db.Column(db.String(20), default='medium')
    default_search = db.Column(db.String(20), default='hotel')
    currency = db.Column(db.String(10), default='CNY')
    save_history = db.Column(db.Boolean, default=True)
    favorites_privacy = db.Column(db.String(20), default='private')

    # 移除backref定义
    user = db.relationship('User', back_populates='settings')

# 表单类定义
class RegistrationForm(FlaskForm):
    username = StringField('用户名', validators=[DataRequired(), Length(min=3, max=20)])
    email = EmailField('电子邮箱', validators=[DataRequired(), Email()])
    password = PasswordField('密码', validators=[DataRequired(), Length(min=6)])

class LoginForm(FlaskForm):
    username = StringField('用户名', validators=[DataRequired()])
    password = PasswordField('密码', validators=[DataRequired()])
    remember = BooleanField('记住我')

class AttractionBookingForm(FlaskForm):
    visit_date = DateField('参观日期', validators=[DataRequired()])
    ticket_count = IntegerField('门票数量', validators=[DataRequired(), NumberRange(min=1, max=10)])
    total_amount = HiddenField('总价')

class FlightBookingForm(FlaskForm):
    flight_datetime = DateField('航班日期', validators=[DataRequired()])
    passenger_count = IntegerField('乘客人数', validators=[DataRequired(), NumberRange(min=1, max=10)])
    total_amount = HiddenField('总价')

class HotelBookingForm(FlaskForm):
    check_in_date = StringField('入住日期', validators=[DataRequired()])
    check_out_date = StringField('退房日期', validators=[DataRequired()])
    room_count = IntegerField('房间数量', validators=[DataRequired(), NumberRange(min=1, max=5)])
    guest_count = IntegerField('入住人数', validators=[DataRequired(), NumberRange(min=1, max=10)])
    requests = SelectMultipleField('特殊要求', choices=[
        ('early_check_in', '提前住'),
        ('late_check_out', '延迟退房'),
        ('high_floor', '高层房间'),
        ('quiet_room', '安静房间')
    ])
    total_amount = HiddenField('总价')

class CommentForm(FlaskForm):
    rating = HiddenField('评分', validators=[DataRequired(message='请选择评分')])
    comment = TextAreaField('评论内容', validators=[DataRequired(message='请填写评论内容')])

class ForgotPasswordForm(FlaskForm):
    email = EmailField('电子邮箱', validators=[DataRequired(), Email()])

# 辅助函数
def get_order_details(booking):
    """获取订详细信息"""
    try:
        product = None
        product_image = 'default.jpg'
        
        # 直接用字符串 ID 进行查询
        if booking.product_type == '酒店' or booking.product_type == 'hotel':
            product = Hotel.query.get(booking.product_id)
            product_image = product.images[0] if product and product.images else 'default_hotel.jpg'
        elif booking.product_type == '航班' or booking.product_type == 'flight':
            product = Flight.query.get(booking.product_id)  # 不需要转换为整数
            product_image = 'Plane.jpg'
        elif booking.product_type == '景点' or booking.product_type == 'attraction':
            product = Attraction.query.get(booking.product_id)
            product_image = product.images[0] if product and product.images else 'default_attraction.jpg'
        
        # 产品类型映射（英文 -> 中文）
        product_type_map = {
            'hotel': '酒店',
            'flight': '航班',
            'attraction': '景点'
        }
        
        # 获取中文产品类型
        product_type_zh = product_type_map.get(booking.product_type, booking.product_type)
            
        return {
            'booking_id': booking.booking_id,
            'product_id': booking.product_id,  # 保持字符串类型
            'product_type': product_type_zh,  # 使用中文产品类型
            'product_name': getattr(product, 'name', None) or getattr(product, 'flight_number', '未知产品'),
            'product_image': url_for('static', filename=f'images/{product_image}'),
            'check_in': booking.check_in,
            'check_out': booking.check_out,
            'date': booking.date,
            'total_price': float(booking.total_price),
            'quantity': booking.quantity,
            'status': booking.status,
            'created_at': booking.created_at or datetime.now(),
            'status_display': {
                '待支付': '待支付',
                '已支付': '已完成',
                '已取消': '已取消',
                '处理中': '处理中'
            }.get(booking.status, booking.status)
        }
    except Exception as e:
        print(f"处理订单 {booking.booking_id} 时出错: {str(e)}")
        return None

# 定义允许的文件扩展名
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

def allowed_file(filename):
    # 检查文件是否允许上传
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_user_features(user_history):
    # 获取用户特征用于推荐
    features = []
    for product_id in user_history:
        booking = Booking.query.filter_by(product_id=product_id).first()
        if booking:
            if booking.product_type == '航班':
                product = Flight.query.get(product_id)
                if product:
                    features.append([float(product.price)])
            elif booking.product_type == '酒店':
                product = Hotel.query.get(product_id)
                if product:
                    features.append([float(product.price_per_night)])
            elif booking.product_type == '景点':
                product = Attraction.query.get(product_id)
                if product:
                    features.append([float(product.ticket_price)])

    if not features:
        return np.array([])

    return np.array(features)

def get_item_by_index(product_id):
    # 根据产品ID获取产品信息
    booking = Booking.query.filter_by(product_id=product_id).first()
    
    if not booking:
        return None
    
    if booking.product_type == '航班':
        item = Flight.query.get(product_id)
        return item
    elif booking.product_type == '酒店':
        item = Hotel.query.get(product_id)
        return item
    elif booking.product_type == '景点':
        item = Attraction.query.get(product_id)
        return item
    return None

# 路由定义
@app.route('/')
def index():
    # 首页路由
    return render_template('index.html')

@app.route('/product/<string:type>/<int:id>')
def product_detail(type, id):
    try:
        if type == 'hotel':
            product = Hotel.query.get_or_404(id)
            template = 'hotel_detail.html'
        elif type == 'flight':
            product = Flight.query.get_or_404(id)
            template = 'flight_detail.html'
        elif type == 'attraction':
            product = Attraction.query.get_or_404(id)
            template = 'attraction_detail.html'
        else:
            return render_template('errors/404.html'), 404
            
        return render_template(template, product=product)
        
    except Exception as e:
        print(f"Error in product_detail: {str(e)}")
        return render_template('errors/500.html'), 500

@app.route('/hotels')
def hotels():
    # 酒店列表页
    page = request.args.get('page', 1, type=int)
    per_page = 10
    keyword = request.args.get('keyword', '')
    price_range = request.args.get('price_range', '')
    rating = request.args.get('rating', '')
    
    query = Hotel.query
    
    if keyword:
        query = query.filter(
            or_(
                Hotel.name.ilike(f'%{keyword}%'),
                Hotel.location.ilike(f'%{keyword}%')
            )
        )
    
    if price_range:
        if price_range == '0-300':
            query = query.filter(Hotel.price_per_night <= 300)
        elif price_range == '300-500':
            query = query.filter(Hotel.price_per_night.between(300, 500))
        elif price_range == '500-1000':
            query = query.filter(Hotel.price_per_night.between(500, 1000))
        elif price_range == '1000+':
            query = query.filter(Hotel.price_per_night >= 1000)
    
    if rating:
        query = query.filter(Hotel.rating >= float(rating))
    
    hotels = query.order_by(Hotel.rating.desc()).paginate(
        page=page, 
        per_page=per_page,
        error_out=False
    )
    
    # 处理数据的amenities字段格式
    for hotel in hotels.items:
        # 如果amenities是字符串形式的JSON，尝试解析它
        if isinstance(hotel.amenities, str):
            try:
                hotel.amenities = json.loads(hotel.amenities)
            except (json.JSONDecodeError, TypeError):
                # 如果解析失败，设为空列表
                hotel.amenities = []
        
        # 如果amenities是None，设为空列表
        if hotel.amenities is None:
            hotel.amenities = []
    
    # 如果是AJAX请求，只返回列表部分内容
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return render_template('partials/_search_results.html', hotels=hotels.items)
    
    # 完整页面请求，返回完整模板
    return render_template('hotels.html', 
                         hotels=hotels,
                         keyword=keyword,
                         price_range=price_range,
                         rating=rating)

@app.route('/flights')
def flights():
    # 航班列表页
    page = request.args.get('page', 1, type=int)
    per_page = 10
    keyword = request.args.get('keyword', '')
    departure_date = request.args.get('departure_date', '')
    price_range = request.args.get('price_range', '')
    airline = request.args.get('airline', '')
    
    query = Flight.query
    
    if keyword:
        query = query.filter(
            or_(
                Flight.departure_city.ilike(f'%{keyword}%'),
                Flight.arrival_city.ilike(f'%{keyword}%')
            )
        )
    
    if departure_date:
        try:
            date_obj = datetime.strptime(departure_date, '%Y-%m-%d').date()
            query = query.filter(func.date(Flight.departure_time) == date_obj)
        except ValueError:
            pass
    
    if price_range:
        if price_range == '0-500':
            query = query.filter(Flight.price <= 500)
        elif price_range == '500-1000':
            query = query.filter(Flight.price.between(500, 1000))
        elif price_range == '1000-2000':
            query = query.filter(Flight.price.between(1000, 2000))
        elif price_range == '2000+':
            query = query.filter(Flight.price >= 2000)
    
    if airline:
        query = query.filter(Flight.airline == airline)
    
    flights = query.order_by(Flight.departure_time).paginate(
        page=page, 
        per_page=per_page,
        error_out=False
    )
    
    airlines = db.session.query(Flight.airline).distinct().all()
    airlines = [airline[0] for airline in airlines if airline[0]]
    
    return render_template('flights.html', 
                         flights=flights,
                         airlines=airlines,
                         keyword=keyword,
                         departure_date=departure_date,
                         price_range=price_range,
                         airline=airline)

@app.route('/attractions')
def attractions():
    # 景列表页
    page = request.args.get('page', 1, type=int)
    per_page = 10
    keyword = request.args.get('keyword', '')
    price_range = request.args.get('price_range', '')
    
    query = Attraction.query
    
    if keyword:
        query = query.filter(
            or_(
                Attraction.name.ilike(f'%{keyword}%'),
                Attraction.description.ilike(f'%{keyword}%')
            )
        )
    
    if price_range:
        if price_range == '0-100':
            query = query.filter(Attraction.ticket_price <= 100)
        elif price_range == '100-200':
            query = query.filter(Attraction.ticket_price.between(100, 200))
        elif price_range == '200-500':
            query = query.filter(Attraction.ticket_price.between(200, 500))
        elif price_range == '500+':
            query = query.filter(Attraction.ticket_price >= 500)
    
    attractions = query.order_by(Attraction.rating.desc()).paginate(
        page=page, 
        per_page=per_page,
        error_out=False
    )
    
    return render_template('attractions.html', 
                         attractions=attractions,
                         keyword=keyword,
                         price_range=price_range)

@app.route('/order_attraction/<string:attraction_id>', methods=['GET', 'POST'])
@login_required
def order_attraction(attraction_id):
    attraction = Attraction.query.get_or_404(attraction_id)
    form = AttractionBookingForm()
    
    if form.validate_on_submit():
        try:
            # 生成订单编号
            booking_id = generate_order_number('A')  # 使用 A 前缀
            
            # 计算总价（包含服务费）
            base_price = float(attraction.ticket_price) * form.ticket_count.data
            service_fee = base_price * 0.06
            total_price = base_price + service_fee
            
            booking = Booking(
                booking_id=booking_id,  # 添加 booking_id
                user_id=current_user.user_id,
                product_type='attraction',  # 使用英文产品类型
                product_id=str(attraction_id),  # 确保转换为字符串
                check_in=form.visit_date.data,  # 使用 visit_date 作为 check_in
                check_out=form.visit_date.data,  # 景点订单 check_in 和 check_out 相同
                total_price=total_price,
                status='待支付',
                quantity=form.ticket_count.data
            )
            
            db.session.add(booking)
            db.session.commit()
            
            # 重定向到支付页面
            return redirect(url_for('pay', booking_id=booking.booking_id))
            
        except Exception as e:
            db.session.rollback()
            print(f"创建景点订单时出错: {str(e)}")
            flash('创建订单失败，请重试', 'error')
            return redirect(url_for('order_attraction', attraction_id=attraction_id))
    
    return render_template('order_attraction.html', 
                         attraction=attraction, 
                         form=form)

@app.route('/order_flight/<string:flight_id>', methods=['GET', 'POST'])
@login_required
def order_flight(flight_id):
    flight = Flight.query.get_or_404(flight_id)
    form = FlightBookingForm()
    
    if form.validate_on_submit():
        try:
            # 检查航班是否有足够的座位
            passenger_count = form.passenger_count.data
            if passenger_count > flight.available_seats:
                flash(f'抱歉，当前航班只剩{flight.available_seats}个座位，无法预订{passenger_count}人', 'error')
                return redirect(url_for('order_flight', flight_id=flight_id))
            
            booking_id = generate_order_number('F')  # 使用 F 前缀
            booking = Booking(
                booking_id=booking_id,
                user_id=current_user.user_id,
                product_type='flight',  # 使用英文产品类型
                product_id=str(flight_id),
                date=form.flight_datetime.data,
                quantity=passenger_count,
                total_price=float(form.total_amount.data),
                status='待支付'
            )
            
            db.session.add(booking)
            db.session.commit()
            
            flash('航班预订成功！')
            return redirect(url_for('pay', booking_id=booking.booking_id))
            
        except Exception as e:
            flash(f'预订失败，请重试。错误信息：{str(e)}')
            return redirect(url_for('order_flight', flight_id=flight_id))
    
    return render_template('order_flight.html', flight=flight, form=form)

@app.route('/order_hotel/<string:hotel_id>', methods=['GET', 'POST'])
@login_required
def order_hotel(hotel_id):
    hotel = Hotel.query.get_or_404(hotel_id)
    form = HotelBookingForm()
    
    if form.validate_on_submit():
        try:
            booking = Booking(
                booking_id=generate_order_number('H'),
                user_id=current_user.user_id,
                product_type='hotel',  # 使用英文产品类型
                product_id=str(hotel_id),  # 确保转换为字符串
                check_in=datetime.strptime(form.check_in_date.data, '%Y-%m-%d'),
                check_out=datetime.strptime(form.check_out_date.data, '%Y-%m-%d'),
                total_price=float(form.total_amount.data),
                status='待支付',
                quantity=form.room_count.data
            )
            
            db.session.add(booking)
            db.session.commit()
            
            return redirect(url_for('pay', booking_id=booking.booking_id))
            
        except Exception as e:
            db.session.rollback()
            print(f"创建酒店订单时出错: {str(e)}")
            flash('创建订单失败，请重试', 'error')
            return redirect(url_for('order_hotel', hotel_id=hotel_id))
    
    return render_template('order_hotel.html', 
                         hotel=hotel, 
                         form=form)

@app.route('/pay/<string:booking_id>')  # 明确指定为 string
@login_required
def pay(booking_id):
    try:
        # 查询订单息
        booking = Booking.query.get(booking_id)  # 直接使用字符串 ID
        if not booking:
            flash('订单不存在', 'error')
            return redirect(url_for('user_orders'))
            
        if booking.user_id != current_user.user_id:
            flash('无权访问此订单', 'error')
            return redirect(url_for('user_orders'))
            
        if booking.status != '待支付':
            flash('订单状态不正确', 'error')
            return redirect(url_for('user_orders'))
        
        # 产品类型映射（英文 -> 中文）
        product_type_map = {
            'hotel': '酒店',
            'flight': '航班',
            'attraction': '景点'
        }
        
        # 获取中文产品类型
        product_type_zh = product_type_map.get(booking.product_type, booking.product_type)
        
        # 获取产品信息
        product_name = ""
        if booking.product_type == 'hotel' or booking.product_type == '酒店':
            product = db.session.get(Hotel, booking.product_id)
            product_name = product.name if product else "未知酒店"
        elif booking.product_type == 'flight' or booking.product_type == '航班':
            product = db.session.get(Flight, booking.product_id)
            product_name = f"{product.flight_number}" if product else "未知航班"
        elif booking.product_type == 'attraction' or booking.product_type == '景点':
            product = db.session.get(Attraction, booking.product_id)
            product_name = product.name if product else "未知景点"
        
        # 计算积分可抵扣金额
        points_discount = min(current_user.points / 100, float(booking.total_price))
        
        return render_template('payment.html',
                             booking=booking,
                             order={
                                 'booking_id': booking.booking_id,
                                 'product_type': product_type_zh,  # 使用中文产品类型
                                 'product_name': product_name,
                                 'create_time': booking.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                                 'total_amount': float(booking.total_price)
                             },
                             points_discount=points_discount,
                             user=current_user)
                              
    except Exception as e:
        print(f"处理支付页面时出错: {str(e)}")
        flash('加载支付页面失败', 'error')
        return redirect(url_for('user_orders'))

@app.route('/process_payment', methods=['POST'])
@login_required
def process_payment():
    try:
        data = request.get_json()
        booking_id = data.get('booking_id')
        payment_method = data.get('payment_method')
        password = data.get('password')
        
        # 使用 db.session.get() 替代 query.get()
        booking = db.session.get(Booking, booking_id)
        if not booking:
            return jsonify({
                'success': False,
                'message': '订单不存在'
            }), 404
            
        # 验证订单所有者
        if booking.user_id != current_user.user_id:
            return jsonify({
                'success': False,
                'message': '无权操作此订单'
            }), 403
            
        # 直接验证原始密码，而不是 password_hash
        if not check_password_hash(current_user.password, password):
            return jsonify({
                'success': False,
                'message': '支付密码错误'
            }), 400
            
        try:
            # 获取积分抵扣信息
            points_discount = data.get('points_discount', 0)
            
            # 创建支付记录
            payment = Payment(
                booking_id=booking_id,
                amount=float(booking.total_price),
                status='已支付'
            )
            db.session.add(payment)
            
            # 更新订单状态
            booking.status = '已支付'
            
            # 如果使用了积分抵扣，扣减用户积分
            if points_discount and float(points_discount) > 0:
                points_to_deduct = int(float(points_discount) * 100)  # 每1元抵扣100积分
                if points_to_deduct > 0 and current_user.points >= points_to_deduct:
                    current_user.points -= points_to_deduct
                    
                    # 记录积分使用历史
                    points_deduct_record = PointsRecord(
                        user_id=current_user.user_id,
                        points=-points_to_deduct,
                        type='使用',
                        description=f'订单 {booking_id} 支付使用积分抵扣'
                    )
                    db.session.add(points_deduct_record)
            
            # 计算并添加积分（实付金额获得积分）
            actual_payment = float(booking.total_price) - float(points_discount or 0)
            points_earned = int(actual_payment)
            current_user.points += points_earned
            
            # 记录积分获得历史
            points_record = PointsRecord(
                user_id=current_user.user_id,
                points=points_earned,
                type='获得',
                description=f'订单 {booking_id} 支付获得积分'
            )
            db.session.add(points_record)
            
            # 如果是航班订单，减少航班的可用座位数
            if booking.product_type == 'flight':
                flight = Flight.query.get(booking.product_id)
                if flight:
                    # 确保座位数不会减少到负数
                    passenger_count = booking.quantity or 1
                    flight.available_seats = max(0, flight.available_seats - passenger_count)
                    print(f"航班 {flight.flight_number} 剩余座位数已更新: {flight.available_seats}")
            
            db.session.commit()
            
            return jsonify({
                'success': True,
                'message': '支付成功',
                'points_earned': points_earned,
                'redirect_url': url_for('user_orders')
            })
            
        except Exception as e:
            db.session.rollback()
            print(f"支付处理失败: {str(e)}")
            return jsonify({
                'success': False,
                'message': '支付处理失败，请重试',
                'error_detail': str(e)
            }), 500
            
    except Exception as e:
        print(f"支付请求处理失败: {str(e)}")
        return jsonify({
            'success': False,
            'message': '系统错误，请重试',
            'error_detail': str(e)
        }), 500

@app.route('/payment_callback/<payment_method>', methods=['POST'])
def payment_callback(payment_method):
    try:
        # 直接使用订单号字符串
        booking_id = request.form.get('order_id')
        if not booking_id:
            return jsonify({'error': '订单号不能为空'}), 400
            
        booking = Booking.query.get_or_404(booking_id)
        
        # 验证订单所有者（如果需要）
        if booking.user_id != current_user.user_id:
            return jsonify({'error': '无权操作此订单'}), 403
            
        # 更新订单状态
        booking.status = '已支付'
        
        # 创建支付记录
        payment = Payment(
            booking_id=booking_id,
            amount=booking.total_price,
            status='已支付'
        )
        db.session.add(payment)
        db.session.commit()
        
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        print(f"处理支付回调时出错: {str(e)}")
        return jsonify({'error': '处理支付回调失败'}), 500
    
@app.route('/cancel_booking/<string:booking_id>', methods=['POST'])
@login_required
def cancel_booking(booking_id):
    try:
        # 查找订单并打印调试信息
        print(f"尝试取消订单: {booking_id}")
        booking = Booking.query.get_or_404(booking_id)
        print(f"找到订单，当前状态: {booking.status}")
        
        # 验证订单所有者
        if booking.user_id != current_user.user_id:
            print(f"订单所有者验证失败: 订单用户ID {booking.user_id} vs 当前用户ID {current_user.user_id}")
            flash('无权取消此订单', 'error')
            return redirect(url_for('user_orders'))
        
        # 允许取消已支付和待支付的订单（仅用于测试）
        if booking.status not in ['待支付', '已支付']:
            print(f"订单状态不允许取消: {booking.status}")
            flash('该订单状态不允许取消', 'error')
            return redirect(url_for('user_orders'))
        
        # 保存原始订单状态
        original_status = booking.status
        
        # 更新订单状态
        print("开始更新订单状态")
        booking.status = '已取消'
        
        # 如果是航班订单且之前是已支付状态，恢复航班的可用座位数
        if booking.product_type == 'flight' and original_status == '已支付':
            flight = Flight.query.get(booking.product_id)
            if flight:
                passenger_count = booking.quantity or 1
                flight.available_seats += passenger_count
                print(f"航班 {flight.flight_number} 取消订单后座位数已恢复: {flight.available_seats}")
        
        db.session.commit()
        print(f"订单状态已更新为: {booking.status}")
        
        flash('订单已成功取消', 'success')
        
    except Exception as e:
        db.session.rollback()
        print(f"取消订单时出错: {str(e)}")
        flash('取消订单失败，请重试', 'error')
    
    return redirect(url_for('user_orders'))

@app.route('/add_to_favorites', methods=['POST'])
@login_required
def add_to_favorites():
    try:
        data = request.get_json()
        product_type = data.get('product_type')  # 确保前端传入英文类型：'hotel', 'flight', 'attraction'
        product_id = data.get('product_id')
        
        if product_type not in ['hotel', 'flight', 'attraction']:
            return jsonify({'success': False, 'message': 'Invalid product type'})
            
        existing = Favorite.query.filter_by(
            user_id=current_user.user_id,
            product_type=product_type,
            product_id=product_id
        ).first()
        
        if existing:
            return jsonify({'success': False, 'message': '已经收藏过了'})
            
        favorite = Favorite(
            user_id=current_user.user_id,
            product_type=product_type,
            product_id=product_id
        )
        db.session.add(favorite)
        db.session.commit()
        
        return jsonify({'success': True, 'message': '收藏成功'})
        
    except Exception as e:
        print(f"添加收藏失败: {str(e)}")
        return jsonify({'success': False, 'message': '添加收藏失败'})

@app.route('/api/favorites/<int:id>', methods=['DELETE'])
@login_required
def remove_favorite(id):
    # 删除收藏
    try:
        favorite = Favorite.query.get_or_404(id)
        if favorite.user_id != current_user.user_id:
            return jsonify({'error': '无权操作此收藏'}), 403
            
        db.session.delete(favorite)
        db.session.commit()
        return jsonify({'success': True})
        
    except Exception as e:
        print(f"删除收藏失败: {str(e)}")
        return jsonify({'error': '删除失败'}), 500

@app.route('/favorites')
@login_required
def favorites():
    try:
        favorites = Favorite.query.filter_by(user_id=current_user.user_id).all()
        favorite_count = len(favorites)  # 计算收藏数量
        
        favorite_items = []
        
        # 产品类型映射（英文 -> 中文）
        product_type_map = {
            'hotel': '酒店',
            'flight': '航班',
            'attraction': '景点'
        }
        
        for favorite in favorites:
            try:
                if favorite.product_type == 'hotel':
                    hotel_id = int(favorite.product_id)
                    item = Hotel.query.get(hotel_id)
                    if item:
                        favorite_items.append({
                            'id': favorite.id,
                            'type': product_type_map.get('hotel', '酒店'),  # 使用中文产品类型
                            'name': item.name,
                            'description': item.description or '',
                            'price': float(item.price_per_night) if item.price_per_night else 0.0,
                            'image_url': url_for('static', filename=item.images[0] if item.images else 'images/hotel-default.jpg'),
                            'detail_url': url_for('order_hotel', hotel_id=item.hotel_id)
                        })
                elif favorite.product_type == 'flight':
                    item = Flight.query.get(favorite.product_id)
                    if item:
                        favorite_items.append({
                            'id': favorite.id,
                            'type': product_type_map.get('flight', '航班'),  # 使用中文产品类型
                            'name': f"{item.flight_number}",
                            'description': (
                                f"航线：{item.departure_city} → {item.arrival_city}\\n"
                                f"起飞：{item.departure_time.strftime('%Y-%m-%d %H:%M')}\\n"
                                f"到达：{item.arrival_time.strftime('%Y-%m-%d %H:%M')}\\n"
                                f"航司：{item.airline}"
                            ),
                            'price': float(item.price) if item.price else 0.0,
                            'image_url': url_for('static', filename='images/Plane.jpg'),
                            'flight_info': {
                                'departure_city': item.departure_city,
                                'arrival_city': item.arrival_city,
                                'departure_time': item.departure_time.strftime('%Y-%m-%d %H:%M'),
                                'arrival_time': item.arrival_time.strftime('%Y-%m-%d %H:%M'),
                                'airline': item.airline,
                                'duration': item.duration
                            },
                            'detail_url': url_for('order_flight', flight_id=item.flight_id)
                        })
                elif favorite.product_type == 'attraction':
                    attraction_id = int(favorite.product_id)
                    item = Attraction.query.get(attraction_id)
                    if item:
                        favorite_items.append({
                            'id': favorite.id,
                            'type': product_type_map.get('attraction', '景点'),  # 使用中文产品类型
                            'name': item.name,
                            'description': item.description or '',
                            'price': float(item.ticket_price) if item.ticket_price else 0.0,
                            'image_url': url_for('static', filename=item.images[0] if item.images else 'images/attraction-default.jpg'),
                            'detail_url': url_for('order_attraction', attraction_id=item.attraction_id)
                        })
        
            except Exception as e:
                print(f"处理单个收藏项时出错: {str(e)}")
                continue
        
        return render_template('favorites.html', favorites=favorite_items, favorite_count=favorite_count)
    
    except Exception as e:
        print(f"获取收藏列表时出错: {str(e)}")
        flash('获取收藏列表失败', 'error')
        return redirect(url_for('user_center'))

@app.route('/add_comment/<string:booking_id>', methods=['GET', 'POST'])
@login_required
def add_comment(booking_id):
    try:
        # 查找订单
        booking = Booking.query.get_or_404(booking_id)
        
        # 验证订单所有者
        if booking.user_id != current_user.user_id:
            flash('无权访问此订单', 'error')
            return redirect(url_for('user_orders'))
        
        # 验证订单状态
        if booking.status != '已支付':
            flash('只能评价已支付的订单', 'error')
            return redirect(url_for('user_orders'))
        
        form = CommentForm()
        
        # 获取产品信息
        product = None
        product_image = 'default.jpg'  # 默认图片
        
        if booking.product_type == 'hotel' or booking.product_type == '酒店':
            product = Hotel.query.get(booking.product_id)
            if product and hasattr(product, 'images') and product.images:
                # 尝试获取第一个图片
                try:
                    # 如果是字符串形式的JSON，尝试解析
                    if isinstance(product.images, str):
                        images = json.loads(product.images)
                        product_image = images[0] if images and len(images) > 0 else 'default_hotel.jpg'
                    # 如果已经是列表
                    elif isinstance(product.images, list) and len(product.images) > 0:
                        product_image = product.images[0]
                    else:
                        product_image = 'default_hotel.jpg'
                except (json.JSONDecodeError, IndexError, TypeError) as e:
                    print(f"解析酒店图片时出错: {str(e)}")
                    product_image = 'default_hotel.jpg'
            else:
                product_image = 'default_hotel.jpg'
                
        elif booking.product_type == 'flight' or booking.product_type == '航班':
            product = Flight.query.get(booking.product_id)
            product_image = 'Plane.jpg'  # 航班使用Plane.jpg图片
            
        elif booking.product_type == 'attraction' or booking.product_type == '景点':
            product = Attraction.query.get(booking.product_id)
            if product and hasattr(product, 'images') and product.images:
                # 尝试获取第一个图片
                try:
                    # 如果是字符串形式的JSON，尝试解析
                    if isinstance(product.images, str):
                        images = json.loads(product.images)
                        product_image = images[0] if images and len(images) > 0 else 'default_attraction.jpg'
                    # 如果已经是列表
                    elif isinstance(product.images, list) and len(product.images) > 0:
                        product_image = product.images[0]
                    else:
                        product_image = 'default_attraction.jpg'
                except (json.JSONDecodeError, IndexError, TypeError) as e:
                    print(f"解析景点图片时出错: {str(e)}")
                    product_image = 'default_attraction.jpg'
            else:
                product_image = 'default_attraction.jpg'
            
        if not product:
            flash('未找到相关产品信息', 'error')
            return redirect(url_for('user_orders'))
        
        # 产品类型映射（英文 -> 中文）
        product_type_map = {
            'hotel': '酒店',
            'flight': '航班',
            'attraction': '景点'
        }
        
        # 获取中文产品类型
        product_type_zh = product_type_map.get(booking.product_type, booking.product_type)
        
        # 构建直接的图片URL，去掉可能重复的前缀
        # 检查是否已包含images/前缀
        if product_image.startswith('images/'):
            # 已有前缀，直接使用
            image_url = f"/static/{product_image}"
        else:
            # 没有前缀，添加images/前缀
            image_url = f"/static/images/{product_image}"
            
        # 打印调试信息
        print(f"产品图片URL: {image_url}")
        
        # 准备评价数据
        review_data = {
            'booking_id': booking.booking_id,
            'product_name': getattr(product, 'name', getattr(product, 'flight_number', '未知')),
            'product_type': product_type_zh,  # 使用中文产品类型
            'order_number': booking.booking_id,
            'created_at': booking.created_at,
            'product_image': image_url
        }
        
        if form.validate_on_submit():
            try:
                # 将产品类型转换为英文存储
                product_type_map = {
                    '酒店': 'hotel',
                    '航班': 'flight',
                    '景点': 'attraction'
                }
                review = Review(
                    user_id=current_user.user_id,
                    product_type=product_type_map.get(booking.product_type, booking.product_type),
                    product_id=booking.product_id,
                    rating=form.rating.data,
                    comment=form.comment.data
                )
                
                db.session.add(review)
                db.session.commit()
                
                flash('评价提交成功', 'success')
                return redirect(url_for('user_orders'))
                
            except Exception as e:
                db.session.rollback()
                flash('评价提交失败，请重试', 'error')
                print(f"提交评价时出错: {str(e)}")
        
        return render_template('add_comment.html', 
                             form=form, 
                             review_data=review_data)
                             
    except Exception as e:
        print(f"准备评论页面时出错: {str(e)}")
        flash('加载评论页面失败，请重试', 'error')
        return redirect(url_for('user_orders'))

@app.route('/view_comments/<string:product_type>/<string:product_id>')
def view_comments(product_type, product_id):
    try:
        page = request.args.get('page', 1, type=int)
        per_page = 10  # 每页显示的评论数
        
        # 获取评论 - 支持中英文产品类型，只显示已批准的评论
        product_type_map = {
            '酒店': 'hotel',
            '航班': 'flight',
            '景点': 'attraction'
        }
        english_product_type = product_type_map.get(product_type, product_type)
        
        # 只获取状态为"已批准"的评论
        reviews = Review.query.filter_by(
            product_type=english_product_type,
            product_id=product_id,
            status='已批准'  # 只显示已批准的评论
        ).order_by(Review.created_at.desc())
        
        # 计算总评分和评分分布（只考虑已批准的评论）
        total_reviews = reviews.count()
        if total_reviews > 0:
            average_rating = round(db.session.query(
                func.avg(Review.rating)
            ).filter_by(
                product_type=english_product_type,
                product_id=product_id,
                status='已批准'  # 只统计已批准的评论
            ).scalar() or 0, 1)
            
            # 计算评分分布（已过滤为只包含已批准的评论）
            rating_distribution = []
            for stars in range(5, 0, -1):
                count = reviews.filter(Review.rating == stars).count()
                percentage = round((count / total_reviews) * 100) if total_reviews > 0 else 0
                rating_distribution.append({
                    'stars': stars,
                    'count': count,
                    'percentage': percentage
                })
        else:
            average_rating = 0
            rating_distribution = [{'stars': i, 'count': 0, 'percentage': 0} for i in range(5, 0, -1)]
        
        # 分页
        paginated_reviews = reviews.paginate(page=page, per_page=per_page, error_out=False)
        
        # 准备评论数据
        comments = []
        for review in paginated_reviews.items:
            user = User.query.get(review.user_id)
            comment_data = {
                'id': review.review_id,
                'username': user.username if user else '未知用户',
                'user_avatar': url_for('static', filename=f'images/{user.avatar_url}') if user else url_for('static', filename='images/default_avatar.png'),
                'rating': review.rating,
                'content': review.comment,
                'create_time': review.created_at.strftime('%Y-%m-%d %H:%M'),
                'images': [],  # 如果有图片功能，在这里添加
                'video_url': None,  # 如果有视频功能，在这里添加
                'likes': 0,  # 如果有点赞功能，在这里添加实际数量
                'liked': False,  # 如果有点赞功能，在这里添加用户是否点赞
                'reply': None,  # 如果有商家回复功能，在这里添加
                'reply_time': None
            }
            comments.append(comment_data)
        
        return render_template('view_comments.html',
                             comments=comments,
                             average_rating=average_rating,
                             total_reviews=total_reviews,
                             rating_distribution=rating_distribution,
                             page=page,
                             total_pages=paginated_reviews.pages or 1)
                             
    except Exception as e:
        print(f"获取评论时出错: {str(e)}")
        flash('加载评论失败，请重试', 'error')
        return redirect(url_for('index'))

@app.route('/view_map')
def view_map():
    """渲染地图页面"""
    try:
        # 获取所有位置数据
        attractions = Attraction.query.filter(Attraction.location.isnot(None)).all()
        hotels = Hotel.query.filter(Hotel.location.isnot(None)).all()
        
        # 调试信息
        print(f"数据库中的景点数量: {len(attractions)}")
        print(f"数据库中的酒店数量: {len(hotels)}")
        
        locations = []
        
        # 处理景点数据
        for attraction in attractions:
            try:
                if not attraction.location:
                    continue
                    
                print(f"处理景点: {attraction.name}")
                print(f"位置数据: {attraction.location}")
                
                # 检查位置数据格式
                location_parts = attraction.location.split(',')
                if len(location_parts) < 2:
                    print(f"无效的位置数据格式: {attraction.location}")
                    continue
                
                # 如果有3个部分，假设是 "地址,纬度,经度" 格式
                if len(location_parts) >= 3:
                    lat, lng = location_parts[-2].strip(), location_parts[-1].strip()
                else:
                    lat, lng = location_parts[0].strip(), location_parts[1].strip()
                
                # 验证经纬度格式
                try:
                    lat_float = float(lat)
                    lng_float = float(lng)
                    
                    # 确保经纬度在合理范围内
                    if not (3 <= lat_float <= 54 and 73 <= lng_float <= 136):
                        print(f"经纬度超出中国范围: {lat},{lng}")
                        # 如果可能是顺序反了，则交换
                        if 73 <= lat_float <= 136 and 3 <= lng_float <= 54:
                            lat, lng = lng, lat
                            lat_float, lng_float = lng_float, lat_float
                            print(f"经纬度顺序可能反了，已交换: {lat},{lng}")
                    
                    # 确保经度和纬度不是反的
                    if 3 <= lng_float <= 54 and 73 <= lat_float <= 136:
                        # 经度和纬度反了，需要交换
                        lat, lng = lng, lat
                        lat_float, lng_float = lng_float, lat_float
                        print(f"经纬度顺序可能反了，已交换: {lat},{lng}")
                            
                    location_data = {
                        'id': attraction.attraction_id,
                        'name': attraction.name,
                        'type': 'attraction',
                        'location': [float(lng), float(lat)],
                        'description': attraction.description or '',
                        'price': float(attraction.ticket_price) if attraction.ticket_price else 0,
                    }
                    
                    # 处理图片URL
                    if attraction.images and len(attraction.images) > 0:
                        location_data['image'] = url_for('static', filename=f'images/{attraction.images[0]}')
                    
                    locations.append(location_data)
                    print(f"成功添加景点: {attraction.name}")
                except ValueError:
                    print(f"无法转换为浮点数: {lat}, {lng}")
                    continue
                    
            except Exception as e:
                print(f"处理景点数据出错 ({attraction.name}): {str(e)}")
                continue

        # 处理酒店数据
        for hotel in hotels:
            try:
                if not hotel.location:
                    continue
                    
                print(f"处理酒店: {hotel.name}")
                print(f"位置数据: {hotel.location}")
                
                # 检查位置数据格式
                location_parts = hotel.location.split(',')
                if len(location_parts) < 2:
                    print(f"无效的位置数据格式: {hotel.location}")
                    continue
                
                # 如果有3个或更多部分，假设是 "地址,纬度,经度" 格式
                if len(location_parts) >= 3:
                    lat, lng = location_parts[-2].strip(), location_parts[-1].strip()
                else:
                    lat, lng = location_parts[0].strip(), location_parts[1].strip()
                
                # 验证经纬度格式
                try:
                    lat_float = float(lat)
                    lng_float = float(lng)
                    
                    # 确保经纬度在合理范围内 (中国大致范围)
                    if not (3 <= lat_float <= 54 and 73 <= lng_float <= 136):
                        print(f"经纬度超出中国范围: {lat},{lng}")
                        # 如果可能是顺序反了，则交换
                        if 73 <= lat_float <= 136 and 3 <= lng_float <= 54:
                            lat, lng = lng, lat
                            lat_float, lng_float = lng_float, lat_float
                            print(f"经纬度顺序可能反了，已交换: {lat},{lng}")
                    
                    # 确保经度和纬度不是反的（再次检查，以防万一）
                    if 3 <= lng_float <= 54 and 73 <= lat_float <= 136:
                        # 经度和纬度反了，需要交换
                        lat, lng = lng, lat
                        lat_float, lng_float = lng_float, lat_float
                        print(f"经纬度顺序可能反了，已交换: {lat},{lng}")
                    
                    location_data = {
                        'id': hotel.hotel_id,
                        'name': hotel.name,
                        'type': 'hotel',
                        'location': [float(lng), float(lat)],
                        'description': hotel.description or '',
                        'price': float(hotel.price_per_night) if hotel.price_per_night else 0,
                    }
                    
                    # 处理图片URL
                    if hotel.images and len(hotel.images) > 0:
                        location_data['image'] = url_for('static', filename=f'images/{hotel.images[0]}')
                    
                    locations.append(location_data)
                    print(f"成功添加酒店: {hotel.name}")
                except ValueError:
                    print(f"无法转换为浮点数: {lat}, {lng}")
                    continue
                    
            except Exception as e:
                print(f"处理酒店数据出错 ({hotel.name}): {str(e)}")
                continue

        print(f"总共处理的位置点数量: {len(locations)}")
        if locations:
            print("第一个位置点示例:", locations[0])

        return render_template(
            'map.html',
            locations=locations,
            map_config={
                'apiKey': 'O4RNH1by59E5siJV8yxMei3CZ2rqBPlm',
                'defaultCenter': {
                    'lat': 34.259247,
                    'lng': 108.940753
                },
                'defaultZoom': 13
            }
        )

    except Exception as e:
        print(f"地图页面加载错误: {str(e)}")
        print(f"错误类型: {e.__class__.__name__}")
        return jsonify({"error": "加载地图失败"}), 500

@app.route('/api/map/search')
def map_search():
    """
    搜索API接口，用于前端AJAX调用
    实际上不需要实现，因为前端会直接调用百度地图API
    保留此接口用于未来可能的扩展功能
    """
    try:
        keyword = request.args.get('keyword', '')
        return jsonify({
            'success': True,
            'message': '请使用百度地图API进行搜索'
        })
    except Exception as e:
        print(f"地图搜索时发生错误: {e}")
        return jsonify({
            'success': False,
            'message': '搜索失败'
        }), 500

@app.route('/api/attractions')
def api_attractions():
    # 获取景点API
    attractions = Attraction.query.all()
    attractions_data = []
    
    for attraction in attractions:
        try:
            if not attraction.location:
                continue
                
            location_parts = attraction.location.split(',')
            if len(location_parts) < 2:
                continue
                
            # 如果有3个或更多部分，假设是 "地址,纬度,经度" 格式
            if len(location_parts) >= 3:
                lat, lng = location_parts[-2].strip(), location_parts[-1].strip()
            else:
                lat, lng = location_parts[0].strip(), location_parts[1].strip()
            
            # 尝试转换为浮点数
            lat_float = float(lat)
            lng_float = float(lng)
            
            # 确保经纬度在合理范围内
            if not (3 <= lat_float <= 54 and 73 <= lng_float <= 136):
                # 如果可能是顺序反了，则交换
                if 73 <= lat_float <= 136 and 3 <= lng_float <= 54:
                    lat, lng = lng, lat
                    lat_float, lng_float = lng_float, lat_float
            
            # 确保经度和纬度不是反的
            if 3 <= lng_float <= 54 and 73 <= lat_float <= 136:
                # 经度和纬度反了，需要交换
                lat, lng = lng, lat
                lat_float, lng_float = lng_float, lat_float
            
            attractions_data.append({
                'name': attraction.name,
                'latitude': lat_float,
                'longitude': lng_float
            })
        except (ValueError, IndexError) as e:
            print(f"处理景点数据时出错: {str(e)}")
            continue
            
    return jsonify(attractions_data)

@app.route('/api/hotels')
def api_hotels():
    # 获取酒店API
    hotels = Hotel.query.all()
    hotels_data = []
    
    for hotel in hotels:
        try:
            if not hotel.location:
                continue
                
            location_parts = hotel.location.split(',')
            if len(location_parts) < 2:
                continue
                
            # 如果有3个或更多部分，假设是 "地址,纬度,经度" 格式
            if len(location_parts) >= 3:
                lat, lng = location_parts[-2].strip(), location_parts[-1].strip()
            else:
                lat, lng = location_parts[0].strip(), location_parts[1].strip()
            
            # 尝试转换为浮点数
            lat_float = float(lat)
            lng_float = float(lng)
            
            # 确保经纬度在合理范围内
            if not (3 <= lat_float <= 54 and 73 <= lng_float <= 136):
                # 如果可能是顺序反了，则交换
                if 73 <= lat_float <= 136 and 3 <= lng_float <= 54:
                    lat, lng = lng, lat
                    lat_float, lng_float = lng_float, lat_float
            
            # 确保经度和纬度不是反的
            if 3 <= lng_float <= 54 and 73 <= lat_float <= 136:
                # 经度和纬度反了，需要交换
                lat, lng = lng, lat
                lat_float, lng_float = lng_float, lat_float
            
            hotels_data.append({
                'name': hotel.name,
                'latitude': lat_float,
                'longitude': lng_float
            })
        except (ValueError, IndexError) as e:
            print(f"处理酒店数据时出错: {str(e)}")
            continue
            
    return jsonify(hotels_data)

@app.route('/recommendations/<int:user_id>', methods=['GET'])
def recommend_for_user(user_id):
    # 为用户推荐产品
    user_bookings = Booking.query.filter_by(user_id=user_id).all()
    user_history = [booking.product_id for booking in user_bookings]

    if not user_history:
        return jsonify({'recommendations': [], 'error': '用户有预订历史！'})

    user_features = get_user_features(user_history)

    if user_features.size == 0:
        return jsonify({'recommendations': [], 'error': '用户特征为空，无法生成推荐'})

    n_samples = len(user_history)
    n_neighbors = min(5, n_samples)

    try:
        distances, indices = recommendation_model.kneighbors(user_features.reshape(1, -1), n_neighbors=n_neighbors)
    except Exception as e:
        return jsonify({'error': f'推荐败: {str(e)}'})

    recommended_items = []
    for index in indices.flatten():
        product_id = user_history[index]
        item = get_item_by_index(product_id)
        if item:
            recommended_items.append({
                'id': product_id,
                'name': item.name,
                'type': 'Flight' if isinstance(item, Flight) else 'Hotel' if isinstance(item, Hotel) else 'Attraction'
            })

    return jsonify({'recommendations': recommended_items})

@app.route('/search')
def search():
    try:
        # 获取搜索参数
        search_type = request.args.get('type', 'all')
        keyword = request.args.get('keyword', '')
        page = request.args.get('page', 1, type=int)
        per_page = 10

        results = []
        
        # 产品类型映射（英文 -> 中文）
        product_type_map = {
            'hotel': '酒店',
            'flight': '航班',
            'attraction': '景点'
        }
        
        if search_type in ['all', 'hotel']:
            hotels = Hotel.query.filter(
                db.or_(
                    Hotel.name.ilike(f'%{keyword}%'),
                    Hotel.location.ilike(f'%{keyword}%'),
                    Hotel.description.ilike(f'%{keyword}%')
                )
            ).paginate(page=page, per_page=per_page, error_out=False)
            
            for hotel in hotels.items:
                results.append({
                    'type': product_type_map.get('hotel', '酒店'),  # 使用中文产品类型
                    'product': hotel
                })

        if search_type in ['all', 'flight']:
            flights = Flight.query.filter(
                db.or_(
                    Flight.departure_city.ilike(f'%{keyword}%'),
                    Flight.arrival_city.ilike(f'%{keyword}%'),
                    Flight.flight_number.ilike(f'%{keyword}%')
                )
            ).paginate(page=page, per_page=per_page, error_out=False)
            
            for flight in flights.items:
                results.append({
                    'type': product_type_map.get('flight', '航班'),  # 使用中文产品类型
                    'product': flight
                })

        if search_type in ['all', 'attraction']:
            attractions = Attraction.query.filter(
                db.or_(
                    Attraction.name.ilike(f'%{keyword}%'),
                    Attraction.location.ilike(f'%{keyword}%'),
                    Attraction.description.ilike(f'%{keyword}%')
                )
            ).paginate(page=page, per_page=per_page, error_out=False)
            
            for attraction in attractions.items:
                results.append({
                    'type': product_type_map.get('attraction', '景点'),  # 使用中文产品类型
                    'product': attraction
                })

        # 检查是否有下一页
        has_next = False
        if search_type == 'all':
            total_results = len(results)
            has_next = total_results == per_page
        else:
            if search_type == 'hotel':
                has_next = hotels.has_next
            elif search_type == 'flight':
                has_next = flights.has_next
            elif search_type == 'attraction':
                has_next = attractions.has_next

        return render_template('partials/_search_results.html', 
                             results=results, 
                             page=page,
                             has_next=has_next,
                             search_type=search_type,
                             keyword=keyword)

    except Exception as e:
        print(f"搜索时出错: {str(e)}")
        return render_template('partials/_search_results.html', 
                             results=[], 
                             page=1,
                             has_next=False,
                             error="搜索索出错，请重试")

@app.route('/register', methods=['GET', 'POST'])
def register():
    # 用户注册
    form = RegistrationForm()
    if form.validate_on_submit():
        username = form.username.data
        password = form.password.data
        email = form.email.data
        
        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            flash('用名已，请选择其他用户名。')
            return redirect(url_for('register'))
            
        password_hash = generate_password_hash(password)
        user = User(username=username, password=password_hash, email=email)
        db.session.add(user)
        db.session.commit()
        
        flash('册成功，请登录。')
        return redirect(url_for('login'))
        
    return render_template('register.html', form=form)

@app.route('/login', methods=['GET', 'POST'])
def login():
    # 用户登录
    form = LoginForm()
    if form.validate_on_submit():
        username = form.username.data
        password = form.password.data
        remember = form.remember.data
        
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            login_user(user, remember=remember)
            flash('登成功。')
            return redirect(url_for('index'))
        else:
            flash('用户名或密码错误。')
            
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    # 用户登出
    logout_user()
    flash('您已功登出。')
    return redirect(url_for('index'))

@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    # 忘记密码
    form = ForgotPasswordForm()
    if form.validate_on_submit():
        email = form.email.data
        user = User.query.filter_by(email=email).first()
        if user:
            flash('重置密码链接已送到您的箱，查收。')
            return redirect(url_for('login'))
        flash('该邮箱未注。')
    return render_template('forgot_password.html', form=form)

@app.route('/user_center')
@login_required
def user_center():
    # 获取订单数
    order_count = Booking.query.filter(
        Booking.user_id == current_user.user_id,
        Booking.status != '已取消'
    ).count()    
    # 获取收藏数
    favorite_count = Favorite.query.filter_by(user_id=current_user.user_id).count()    
    return render_template('user_center.html', order_count=order_count, favorite_count=favorite_count)

@app.route('/user/orders')
@login_required
def user_orders():
    # 获取未取消的订单
    bookings = Booking.query.filter(
        Booking.user_id == current_user.user_id,
        Booking.status != '已取消'  # 过滤掉已取消的订单
    ).all()
    
    order_count = len(bookings)  # 计算订单数量
    booking_details = []
    
    # 添加产品类型映射（英文 -> 中文）
    product_type_map = {
        'hotel': '酒店',
        'flight': '航班',
        'attraction': '景点'
    }
    
    for booking in bookings:
        product = None
        product_name = ""
        
        try:
            if booking.product_type == 'hotel' or booking.product_type == '酒店':
                product = Hotel.query.filter(Hotel.hotel_id == str(booking.product_id)).first()
                product_name = product.name if product else "未知酒店"
            elif booking.product_type == 'flight' or booking.product_type == '航班':
                product = Flight.query.filter(Flight.flight_id == str(booking.product_id)).first()
                product_name = f"{product.flight_number}" if product else "未知航班"
            elif booking.product_type == 'attraction' or booking.product_type == '景点':
                product = Attraction.query.filter(Attraction.attraction_id == str(booking.product_id)).first()
                product_name = product.name if product else "未知景点"
            
            # 获取中文产品类型
            product_type_zh = product_type_map.get(booking.product_type, booking.product_type)
            
            booking_dict = {
                'booking_id': booking.booking_id,
                'product_type': product_type_zh,  # 使用中文产品类型
                'product_name': product_name,
                'check_in': booking.check_in,
                'check_out': booking.check_out,
                'date': booking.date,
                'total_price': float(booking.total_price) if booking.total_price else 0.0,
                'status': booking.status,
                'created_at': booking.created_at or datetime.now()
            }
            
            booking_details.append(booking_dict)
        
        except Exception as e:
            print(f"处理订单 {booking.booking_id} 时出错: {str(e)}")
            continue
    
    return render_template('bookings.html', bookings=booking_details, order_count=order_count)

@app.route('/user/points')
@login_required
def user_points():
    # 用户积分
    point_history = PointHistory.query.filter_by(user_id=current_user.user_id)\
        .order_by(PointHistory.created_at.desc()).all()
    
    return render_template('points.html', 
                           current_points=current_user.points,
                           point_history=point_history)

@app.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    if request.method == 'POST':
        try:
            data = request.get_json()
            setting_type = data.get('type')
            setting_data = data.get('data')

            # 获取或创建用户设置
            user_settings = UserSettings.query.filter_by(user_id=current_user.user_id).first()
            if not user_settings:
                user_settings = UserSettings(
                    user_id=current_user.user_id,
                    dark_mode=False,
                    font_size='medium',
                    default_search='hotel',
                    currency='CNY',
                    save_history=True,
                    favorites_privacy='private'
                )
                db.session.add(user_settings)

            # 更新设置
            if setting_type == 'appearance':
                if 'dark_mode' in setting_data:
                    user_settings.dark_mode = setting_data['dark_mode']
                if 'font_size' in setting_data:
                    user_settings.font_size = setting_data['font_size']
            # 处理账户注销
            elif setting_type == 'deactivate':
                # 删除用户相关数据
                # 1. 删除用户设置
                UserSettings.query.filter_by(user_id=current_user.user_id).delete()
                
                # 2. 删除用户收藏
                Favorite.query.filter_by(user_id=current_user.user_id).delete()
                
                # 3. 删除用户评论
                Review.query.filter_by(user_id=current_user.user_id).delete()
                
                # 4. 删除用户积分记录
                PointsRecord.query.filter_by(user_id=current_user.user_id).delete()
                PointHistory.query.filter_by(user_id=current_user.user_id).delete()
                
                # 5. 删除用户订单相关数据
                # 先获取用户所有订单ID
                user_bookings = Booking.query.filter_by(user_id=current_user.user_id).all()
                booking_ids = [booking.booking_id for booking in user_bookings]
                
                # 删除相关支付记录
                if booking_ids:
                    Payment.query.filter(Payment.booking_id.in_(booking_ids)).delete(synchronize_session=False)
                
                # 删除订单
                Booking.query.filter_by(user_id=current_user.user_id).delete()
                
                # 6. 最后删除用户账户
                user_id = current_user.user_id  # 保存用户ID以便日志记录
                User.query.filter_by(user_id=current_user.user_id).delete()
                
                # 记录账户删除操作到系统日志
                print(f"用户账户已删除: ID={user_id}, 用户名={current_user.username}")
                
                # 提交所有更改
                db.session.commit()
                
                # 返回成功信息并通知前端用户已注销
                return jsonify({
                    'success': True,
                    'message': '账户已成功注销',
                    'redirect': url_for('logout')
                })
            # 处理修改密码
            elif setting_type == 'change_password':
                old_password = setting_data.get('old_password')
                new_password = setting_data.get('new_password')
                confirm_password = setting_data.get('confirm_password')
                
                # 验证输入
                if not old_password or not new_password or not confirm_password:
                    return jsonify({
                        'success': False,
                        'message': '所有密码字段都必须填写'
                    }), 400
                
                # 验证旧密码是否正确
                if not check_password_hash(current_user.password, old_password):
                    return jsonify({
                        'success': False, 
                        'message': '原密码输入错误'
                    }), 400
                
                # 验证新密码和确认密码是否一致
                if new_password != confirm_password:
                    return jsonify({
                        'success': False,
                        'message': '新密码和确认密码不一致'
                    }), 400
                
                # 验证新密码是否符合要求（至少6位）
                if len(new_password) < 6:
                    return jsonify({
                        'success': False, 
                        'message': '新密码至少需要6位'
                    }), 400
                
                # 更新密码
                current_user.password = generate_password_hash(new_password)
                db.session.commit()
                
                return jsonify({
                    'success': True,
                    'message': '密码修改成功'
                })

            # 提交其他类型的设置更改
            db.session.commit()
            return jsonify({
                'success': True,
                'message': '设置已更新',
                'data': {
                    'dark_mode': user_settings.dark_mode,
                    'font_size': user_settings.font_size
                }
            })

        except Exception as e:
            db.session.rollback()
            return jsonify({'error': str(e)}), 400

    # GET 请求处理
    user_settings = UserSettings.query.filter_by(user_id=current_user.user_id).first()
    if not user_settings:
        user_settings = UserSettings(user_id=current_user.user_id)
        db.session.add(user_settings)
        db.session.commit()
    
    return render_template('settings.html', user_settings=user_settings)

@app.route('/points/exchange')
@login_required
def exchange_points():
    # 积分兑换
    exchange_items = ExchangeItem.query.all()
    return render_template('exchange_points.html', exchange_items=exchange_items)

@app.route('/points/rules')
def points_rules():
    # 积分规则
    return render_template('points_rules.html')

@app.route('/points/exchange/<int:item_id>', methods=['POST'])
@login_required
def exchange_item(item_id):
    # 兑换商品
    try:
        item = ExchangeItem.query.get_or_404(item_id)
        
        if current_user.points < item.points:
            flash('积分不足', 'error')
            return redirect(url_for('exchange_points'))
            
        if item.stock <= 0:
            flash('商品库存不足', 'error')
            return redirect(url_for('exchange_points'))
            
        current_user.points -= item.points
        item.stock -= 1
        
        point_history = PointHistory(
            user_id=current_user.user_id,
            points=-item.points,
            description=f'兑换商品：{item.name}'
        )
        
        db.session.add(point_history)
        db.session.commit()
        
        flash(f'成功兑换 {item.name}', 'success')
        return redirect(url_for('exchange_points'))
        
    except Exception as e:
        db.session.rollback()
        flash('兑换失败，请重试', 'error')
        print(f"Error exchanging points: {str(e)}")
        return redirect(url_for('exchange_points'))

@app.route('/update-profile', methods=['POST'])
@login_required
def update_profile():
    # 更新用户资料
    try:
        username = request.form.get('username')
        email = request.form.get('email')
        phone = request.form.get('phone')
        bio = request.form.get('bio')

        if username != current_user.username:
            existing_user = User.query.filter_by(username=username).first()
            if existing_user:
                flash('用户名已存在', 'error')
                return redirect(url_for('user_center'))

        if email != current_user.email:
            existing_email = User.query.filter_by(email=email).first()
            if existing_email:
                flash('邮箱已被使用', 'error')
                return redirect(url_for('user_center'))

        current_user.username = username
        current_user.email = email
        current_user.phone = phone
        current_user.bio = bio

        db.session.commit()
        flash('个人资料更新成功', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash('更新失败，请重试', 'error')
        print(f"Error updating profile: {str(e)}")
    
    return redirect(url_for('user_center'))

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/help')
def help():
    return render_template('help.html')

@app.route('/terms')
def terms():
    return render_template('terms.html')

@app.route('/privacy')
def privacy():
    return render_template('privacy.html')

# 错误处理
@app.errorhandler(404)
def not_found_error(error):
    # 处理404错误
    print(f"404 Error: {error}")
    return "File not found", 404

@app.errorhandler(500)
def internal_server_error(e):
    # 处理500错误
    return render_template('errors/500.html'), 500

# 主程序入口
if __name__ == "__main__":
    app.run(debug=True)

