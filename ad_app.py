from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_required, current_user, UserMixin, login_user, logout_user
from datetime import datetime
import os
from werkzeug.utils import secure_filename
from flask_wtf.csrf import CSRFProtect
import uuid
import json

# 创建应用
app = Flask(__name__, template_folder='templates', static_folder='static')

# 基础配置
app.config.update(
    SECRET_KEY='114514',
    SQLALCHEMY_DATABASE_URI='mysql+pymysql://root:12345678@localhost/awp?charset=utf8mb4',  # 数据库连接字符串
    DEBUG=True,
    SEND_FILE_MAX_AGE_DEFAULT=0,
    SQLALCHEMY_ENGINE_OPTIONS={
        "pool_pre_ping": True,
        "pool_recycle": 300,
        "connect_args": {"charset": "utf8mb4"}
    },
    UPLOAD_FOLDER='static/images',
    MAX_CONTENT_LENGTH=16 * 1024 * 1024
)

# 初始化扩展
db = SQLAlchemy(app)
csrf = CSRFProtect(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# 添加管理员模型
class Admin(UserMixin, db.Model):
    __tablename__ = 'admins'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)

    def get_id(self):
        return str(self.id)

# 重新定义 Hotel 模型（而不是从主应用导入）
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

# 添加航班和景点模型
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

# 在其他模型定义之后，添加 Review 模型
class Review(db.Model):
    __tablename__ = 'reviews'
    review_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), nullable=False)
    product_type = db.Column(db.String(20), nullable=False)  # 'hotel', 'flight', 'attraction'
    product_id = db.Column(db.String(32), nullable=False)
    rating = db.Column(db.Float, nullable=False)
    comment = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default='待审核')  # '待审核', '已批准', '已拒绝'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # 关联用户表
    user = db.relationship('User', backref=db.backref('reviews', lazy=True))

    @property
    def product_name(self):
        """动态获取产品名称"""
        if self.product_type == 'hotel':
            product = Hotel.query.get(self.product_id)
        elif self.product_type == 'flight':
            product = Flight.query.get(self.product_id)
        elif self.product_type == 'attraction':
            product = Attraction.query.get(self.product_id)
        else:
            return '未知产品'
            
        return product.name if product else '已删除的产品'

# 由于 Review 模型依赖 User 模型，我们也需要添加 User 模型
class User(db.Model):
    __tablename__ = 'users'
    user_id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(Admin, int(user_id))

# 文件类型检查函数
def allowed_file(filename):
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/')
def index():
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    hotels_count = Hotel.query.count()
    flights_count = Flight.query.count()
    attractions_count = Attraction.query.count()
    return render_template('admin/dashboard.html', 
                         hotels_count=hotels_count,
                         flights_count=flights_count,
                         attractions_count=attractions_count)

@app.route('/admin/hotels')
@login_required
def admin_hotels():
    page = request.args.get('page', 1, type=int)
    per_page = 10  # 每页显示10条记录
    search = request.args.get('search', '')
    
    query = Hotel.query
    if search:
        query = query.filter(
            db.or_(
                Hotel.name.ilike(f'%{search}%'),
                Hotel.location.ilike(f'%{search}%')
            )
        )
    
    hotels = query.paginate(page=page, per_page=per_page, error_out=False)
    return render_template('admin/hotels.html', hotels=hotels, search=search)

@app.route('/admin/flights')
@login_required
def admin_flights():
    page = request.args.get('page', 1, type=int)
    per_page = 10  # 每页显示10条记录
    search = request.args.get('search', '')
    
    query = Flight.query
    if search:
        query = query.filter(
            db.or_(
                Flight.flight_number.ilike(f'%{search}%'),
                Flight.airline.ilike(f'%{search}%'),
                Flight.departure_city.ilike(f'%{search}%'),
                Flight.arrival_city.ilike(f'%{search}%')
            )
        )
    
    flights = query.paginate(page=page, per_page=per_page, error_out=False)
    return render_template('admin/flights.html', flights=flights, search=search)

@app.route('/admin/edit_flight/<string:flight_id>', methods=['GET', 'POST'])
@login_required
def edit_flight(flight_id):
    flight = db.session.get(Flight, flight_id)
    if not flight:
        flash('航班不存在', 'error')
        return redirect(url_for('admin_flights'))
    
    if request.method == 'POST':
        try:
            flight.flight_number = request.form.get('flight_number')
            flight.airline = request.form.get('airline')
            flight.departure_city = request.form.get('departure_city')
            flight.arrival_city = request.form.get('arrival_city')
            flight.departure_time = datetime.strptime(request.form.get('departure_time'), '%Y-%m-%dT%H:%M')
            flight.arrival_time = datetime.strptime(request.form.get('arrival_time'), '%Y-%m-%dT%H:%M')
            flight.price = request.form.get('price')
            flight.available_seats = request.form.get('available_seats')
            
            db.session.commit()
            flash('航班信息更新成功', 'success')
            
        except Exception as e:
            db.session.rollback()
            flash(f'更新失败：{str(e)}', 'error')
            
        return redirect(url_for('admin_flights'))
        
    return render_template('admin/edit_flight.html', flight=flight)

@app.route('/admin/attractions')
@login_required
def admin_attractions():
    page = request.args.get('page', 1, type=int)
    per_page = 10  # 每页显示10条记录
    search = request.args.get('search', '')
    
    query = Attraction.query
    if search:
        query = query.filter(
            db.or_(
                Attraction.name.ilike(f'%{search}%'),
                Attraction.location.ilike(f'%{search}%')
            )
        )
    
    attractions = query.paginate(page=page, per_page=per_page, error_out=False)
    return render_template('admin/attractions.html', attractions=attractions, search=search)

@app.route('/admin/edit_attraction/<string:attraction_id>', methods=['GET', 'POST'])
@login_required
def edit_attraction(attraction_id):
    attraction = db.session.get(Attraction, attraction_id)
    if not attraction:
        flash('景点不存在', 'error')
        return redirect(url_for('admin_attractions'))
    
    if request.method == 'POST':
        try:
            # 处理新上传的图片
            images = request.files.getlist('images')
            new_image_paths = []
            
            for image in images:
                if image and allowed_file(image.filename):
                    # 直接使用原始文件名，不保存文件
                    filename = secure_filename(image.filename)
                    # 构建与数据库一致的路径格式
                    new_image_paths.append(f"images/{filename}")
            
            # 合并现有图片和新图片
            current_images = attraction.images or []
            if isinstance(current_images, str):
                # 如果是字符串，尝试解析为JSON
                try:
                    current_images = json.loads(current_images)
                except:
                    current_images = [current_images]
            attraction.images = current_images + new_image_paths
            
            # 处理设施信息，转换为数据库格式
            facility_keys = request.form.getlist('facility_keys')
            facilities = {}
            
            # 定义设施信息映射
            facility_mapping = {
                'rest': {'icon': '☕', 'name': '休息区'},
                'shop': {'icon': '🏪', 'name': '文创商店'},
                'guide': {'icon': '🎤', 'name': '讲解服务'},
                'locker': {'icon': '👜', 'name': '存包处'},
                'parking': {'icon': '🅿', 'name': '停车场'},
                'toilet': {'icon': '🚻', 'name': '卫生间'}
            }
            
            # 根据选中的设施键构建设施对象
            for key in facility_keys:
                if key in facility_mapping:
                    facilities[key] = facility_mapping[key]
            
            # 更新其他字段
            attraction.name = request.form.get('name', attraction.name)
            attraction.description = request.form.get('description', attraction.description)
            attraction.ticket_price = request.form.get('ticket_price', attraction.ticket_price)
            attraction.location = request.form.get('location', attraction.location)
            attraction.opening_hours = request.form.get('opening_hours', attraction.opening_hours)
            attraction.facilities = facilities  # 使用格式化的设施对象
            attraction.visit_duration = request.form.get('visit_duration', attraction.visit_duration)
            
            db.session.commit()
            flash('景点信息更新成功', 'success')
            
        except Exception as e:
            db.session.rollback()
            flash(f'更新失败：{str(e)}', 'error')
            
        return redirect(url_for('admin_attractions'))
    
    # 准备已选设施的键，用于在表单中预选
    selected_facilities = []
    if attraction.facilities:
        if isinstance(attraction.facilities, str):
            try:
                facilities_dict = json.loads(attraction.facilities)
                selected_facilities = list(facilities_dict.keys())
            except:
                selected_facilities = []
        else:
            selected_facilities = list(attraction.facilities.keys())
    
    return render_template('admin/edit_attraction.html', attraction=attraction, selected_facilities=selected_facilities)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = Admin.query.filter_by(username=username).first()
        
        if user and user.password == password:
            login_user(user)
            return redirect(url_for('admin_hotels'))
        flash('用户名或密码错误', 'error')
    
    return render_template('admin/login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/admin/edit_hotel/<string:hotel_id>', methods=['GET', 'POST'])
@login_required
def edit_hotel(hotel_id):
    hotel = db.session.get(Hotel, hotel_id)
    if not hotel:
        flash('酒店不存在', 'error')
        return redirect(url_for('admin_hotels'))
    
    if request.method == 'POST':
        try:
            # 处理新上传的图片
            images = request.files.getlist('images')
            new_image_paths = []
            
            for image in images:
                if image and allowed_file(image.filename):
                    # 直接使用原始文件名，不保存文件
                    filename = secure_filename(image.filename)
                    # 构建与数据库一致的路径格式
                    new_image_paths.append(f"images/{filename}")
            
            # 合并现有图片和新图片
            current_images = hotel.images or []
            if isinstance(current_images, str):
                # 如果是字符串，尝试解析为JSON
                try:
                    current_images = json.loads(current_images)
                except:
                    current_images = [current_images]
            hotel.images = current_images + new_image_paths
            
            # 更新其他字段
            hotel.name = request.form.get('name', hotel.name)
            hotel.description = request.form.get('description', hotel.description)
            hotel.price_per_night = request.form.get('price_per_night', hotel.price_per_night)
            hotel.location = request.form.get('location', hotel.location)
            
            db.session.commit()
            flash('酒店信息更新成功', 'success')
            
        except Exception as e:
            db.session.rollback()
            flash(f'更新失败：{str(e)}', 'error')
            
        return redirect(url_for('admin_hotels'))
        
    return render_template('admin/edit_hotel.html', hotel=hotel)

@app.route('/admin/review_comments')
@login_required
def review_comments():
    # 获取待审核的评论
    reviews = Review.query.filter_by(status='待审核').all()
    return render_template('admin/review_comments.html', reviews=reviews)

@app.route('/admin/approve_comment/<int:review_id>', methods=['POST'])
@login_required
def approve_comment(review_id):
    review = db.session.get(Review, review_id)
    if review:
        review.status = '已批准'
        db.session.commit()
        flash('评论已批准', 'success')
    else:
        flash('评论不存在', 'error')
    return redirect(url_for('review_comments'))

@app.route('/admin/reject_comment/<int:review_id>', methods=['POST'])
@login_required
def reject_comment(review_id):
    review = db.session.get(Review, review_id)
    if review:
        review.status = '已拒绝'
        db.session.commit()
        flash('评论已拒绝', 'success')
    else:
        flash('评论不存在', 'error')
    return redirect(url_for('review_comments'))

@app.route('/admin/delete_attraction/<string:attraction_id>', methods=['POST'])
@login_required
def delete_attraction(attraction_id):
    try:
        attraction = db.session.get(Attraction, attraction_id)
        if attraction:
            # 删除关联的图片文件
            if attraction.images:
                for image_path in attraction.images:
                    if isinstance(image_path, str):
                        full_path = os.path.join(app.static_folder, image_path)
                        if os.path.exists(full_path):
                            os.remove(full_path)
            
            # 删除数据库记录
            db.session.delete(attraction)
            db.session.commit()
            return jsonify({'success': True, 'message': '景点删除成功'})
        return jsonify({'success': False, 'message': '景点不存在'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})

@app.route('/admin/delete_hotel_image/<string:hotel_id>', methods=['POST'])
@login_required
def delete_hotel_image(hotel_id):
    try:
        hotel = db.session.get(Hotel, hotel_id)
        if not hotel:
            return jsonify({'success': False, 'message': '酒店不存在'})
            
        image_path = request.json.get('image_path')
        if not image_path:
            return jsonify({'success': False, 'message': '未指定要删除的图片'})
        
        # 标准化路径分隔符为正斜杠
        image_path = image_path.replace('\\', '/')
        
        # 确保 hotel.images 是列表并标准化所有路径
        if isinstance(hotel.images, str):
            hotel.images = [hotel.images]
        hotel.images = [path.replace('\\', '/') for path in hotel.images]
        
        # 检查图片是否存在于酒店的图片列表中
        if image_path in hotel.images:
            # 从数据库中移除图片路径
            hotel.images.remove(image_path)
            
            # 删除实际文件
            full_path = os.path.join(app.static_folder, image_path)
            if os.path.exists(full_path):
                os.remove(full_path)
                
            # 如果列表为空，设置为 None 或 []
            if not hotel.images:
                hotel.images = None  # 或 []，取决于你的需求
                
            db.session.commit()
            return jsonify({'success': True, 'message': '图片删除成功'})
        
        return jsonify({'success': False, 'message': '图片不存在于酒店图片列表中'})
        
    except Exception as e:
        db.session.rollback()
        print(f"Error deleting image: {str(e)}")
        return jsonify({'success': False, 'message': f'删除失败：{str(e)}'})

@app.route('/admin/add_hotel', methods=['GET', 'POST'])
@login_required
def add_hotel():
    if request.method == 'POST':
        try:
            # 获取当前最大ID
            max_hotel_id = db.session.query(db.func.max(Hotel.hotel_id)).scalar()
            
            # 生成新的整数ID
            try:
                # 尝试将现有ID转换为整数并加1
                hotel_id = str(int(max_hotel_id) + 1)
            except (ValueError, TypeError):
                # 如果转换失败，查询所有酒店ID并找出最大的数字ID
                hotels = Hotel.query.all()
                numeric_ids = []
                for hotel in hotels:
                    try:
                        numeric_ids.append(int(hotel.hotel_id))
                    except (ValueError, TypeError):
                        pass
                
                if numeric_ids:
                    hotel_id = str(max(numeric_ids) + 1)
                else:
                    hotel_id = "1"
            
            # 处理上传的图片
            images = request.files.getlist('images')
            image_paths = []
            
            for image in images:
                if image and allowed_file(image.filename):
                    # 直接使用原始文件名，不保存文件
                    filename = secure_filename(image.filename)
                    # 构建与数据库一致的路径格式
                    image_paths.append(f"images/{filename}")
            
            # 创建新酒店
            hotel = Hotel(
                hotel_id=hotel_id,
                name=request.form.get('name'),
                location=request.form.get('location'),
                description=request.form.get('description'),
                price_per_night=request.form.get('price_per_night'),
                room_type=request.form.get('room_type'),
                images=image_paths,  # 直接使用路径列表
                rating=0.0,  # 初始评分为0
                amenities=request.form.getlist('amenities') if 'amenities' in request.form else []
            )
            
            db.session.add(hotel)
            db.session.commit()
            flash('酒店添加成功', 'success')
            return redirect(url_for('admin_hotels'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'添加酒店失败: {str(e)}', 'error')
            return redirect(url_for('add_hotel'))
    
    return render_template('admin/add_hotel.html')

@app.route('/admin/add_flight', methods=['GET', 'POST'])
@login_required
def add_flight():
    if request.method == 'POST':
        try:
            # 获取当前最大ID
            max_flight_id = db.session.query(db.func.max(Flight.flight_id)).scalar()
            
            # 生成新的整数ID
            try:
                # 尝试将现有ID转换为整数并加1
                flight_id = str(int(max_flight_id) + 1)
            except (ValueError, TypeError):
                # 如果转换失败，查询所有航班ID并找出最大的数字ID
                flights = Flight.query.all()
                numeric_ids = []
                for flight in flights:
                    try:
                        numeric_ids.append(int(flight.flight_id))
                    except (ValueError, TypeError):
                        pass
                
                if numeric_ids:
                    flight_id = str(max(numeric_ids) + 1)
                else:
                    flight_id = "1"
            
            # 创建新航班
            flight = Flight(
                flight_id=flight_id,
                flight_number=request.form.get('flight_number'),
                airline=request.form.get('airline'),
                departure_city=request.form.get('departure_city'),
                arrival_city=request.form.get('arrival_city'),
                departure_time=datetime.strptime(request.form.get('departure_time'), '%Y-%m-%dT%H:%M'),
                arrival_time=datetime.strptime(request.form.get('arrival_time'), '%Y-%m-%dT%H:%M'),
                price=request.form.get('price'),
                available_seats=request.form.get('available_seats'),
                description=request.form.get('description'),
                rating=0.0  # 初始评分为0
            )
            
            db.session.add(flight)
            db.session.commit()
            flash('航班添加成功', 'success')
            return redirect(url_for('admin_flights'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'添加航班失败: {str(e)}', 'error')
            return redirect(url_for('add_flight'))
    
    return render_template('admin/add_flight.html')

@app.route('/admin/add_attraction', methods=['GET', 'POST'])
@login_required
def add_attraction():
    if request.method == 'POST':
        try:
            # 获取当前最大ID
            max_attraction_id = db.session.query(db.func.max(Attraction.attraction_id)).scalar()
            
            # 生成新的整数ID
            try:
                # 尝试将现有ID转换为整数并加1
                attraction_id = str(int(max_attraction_id) + 1)
            except (ValueError, TypeError):
                # 如果转换失败，查询所有景点ID并找出最大的数字ID
                attractions = Attraction.query.all()
                numeric_ids = []
                for attraction in attractions:
                    try:
                        numeric_ids.append(int(attraction.attraction_id))
                    except (ValueError, TypeError):
                        pass
                
                if numeric_ids:
                    attraction_id = str(max(numeric_ids) + 1)
                else:
                    attraction_id = "1"
            
            # 处理上传的图片
            images = request.files.getlist('images')
            image_paths = []
            
            for image in images:
                if image and allowed_file(image.filename):
                    # 直接使用原始文件名，不保存文件
                    filename = secure_filename(image.filename)
                    # 构建与数据库一致的路径格式
                    image_paths.append(f"images/{filename}")
            
            # 处理设施信息，转换为数据库格式
            facility_keys = request.form.getlist('facility_keys')
            facilities = {}
            
            # 定义设施信息映射
            facility_mapping = {
                'rest': {'icon': '☕', 'name': '休息区'},
                'shop': {'icon': '🏪', 'name': '文创商店'},
                'guide': {'icon': '🎤', 'name': '讲解服务'},
                'locker': {'icon': '👜', 'name': '存包处'},
                'parking': {'icon': '🅿', 'name': '停车场'},
                'toilet': {'icon': '🚻', 'name': '卫生间'}
            }
            
            # 根据选中的设施键构建设施对象
            for key in facility_keys:
                if key in facility_mapping:
                    facilities[key] = facility_mapping[key]
            
            # 创建新景点
            attraction = Attraction(
                attraction_id=attraction_id,
                name=request.form.get('name'),
                location=request.form.get('location'),
                description=request.form.get('description'),
                ticket_price=request.form.get('ticket_price'),
                opening_hours=request.form.get('opening_hours'),
                rating=0.0,  # 初始评分为0
                images=image_paths,  # 直接使用路径列表
                facilities=facilities,  # 使用格式化的设施对象
                visit_duration=request.form.get('visit_duration', 60)  # 默认参观时长为60分钟
            )
            
            db.session.add(attraction)
            db.session.commit()
            flash('景点添加成功', 'success')
            return redirect(url_for('admin_attractions'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'添加景点失败: {str(e)}', 'error')
            return redirect(url_for('add_attraction'))
    
    return render_template('admin/add_attraction.html')

@app.route('/admin/delete_flight/<string:flight_id>', methods=['POST'])
@login_required
def delete_flight(flight_id):
    try:
        flight = db.session.get(Flight, flight_id)
        if flight:
            # 删除数据库记录
            db.session.delete(flight)
            db.session.commit()
            return jsonify({'success': True, 'message': '航班删除成功'})
        return jsonify({'success': False, 'message': '航班不存在'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})

@app.route('/admin/delete_hotel/<string:hotel_id>', methods=['POST'])
@login_required
def delete_hotel(hotel_id):
    try:
        hotel = db.session.get(Hotel, hotel_id)
        if hotel:
            # 删除关联的图片文件
            if hotel.images:
                for image_path in hotel.images:
                    if isinstance(image_path, str):
                        full_path = os.path.join(app.static_folder, image_path)
                        if os.path.exists(full_path):
                            os.remove(full_path)
            
            # 删除数据库记录
            db.session.delete(hotel)
            db.session.commit()
            return jsonify({'success': True, 'message': '酒店删除成功'})
        return jsonify({'success': False, 'message': '酒店不存在'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})

def init_admin():
    print("开始初始化...")
    with app.app_context():
        try:
            # 创建所有表
            db.create_all()
            print("数据库表创建成功")
            
            # 检查是否已存在管理员
            admin = Admin.query.filter_by(username='admin').first()
            if not admin:
                print("创建默认管理员账号...")
                admin = Admin(username='admin', password='admin123')
                db.session.add(admin)
                db.session.commit()
                print("默认管理员账号创建成功")
            else:
                print("管理员账号已存在")
                
        except Exception as e:
            print(f"初始化过程中出错: {str(e)}")
            db.session.rollback()

if __name__ == '__main__':
    # 确保上传文件夹存在
    upload_folder = os.path.join(app.static_folder, 'images')
    os.makedirs(upload_folder, exist_ok=True)
    
    # 初始化管理员账号
    init_admin()
    
    # 运行应用
    app.run(debug=True, port=5001)