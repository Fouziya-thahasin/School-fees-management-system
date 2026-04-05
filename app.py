from flask import Flask, render_template, request, redirect, url_for, session, jsonify, send_file
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.units import inch
import io
import os
import hashlib

app = Flask(__name__)
app.secret_key = 'schoolfees2024xyzkey'

DB_USER = 'root'
DB_PASSWORD = '311425'
DB_HOST = 'localhost'
DB_PORT = '3306'
DB_NAME = 'school_fees'

app.config['SQLALCHEMY_DATABASE_URI'] = f'mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)


class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    grade = db.Column(db.String(10), nullable=False)
    section = db.Column(db.String(5), nullable=False)
    parent_name = db.Column(db.String(100))
    phone = db.Column(db.String(15))
    payments = db.relationship('Payment', backref='student', lazy=True)


class FeeStructure(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    grade = db.Column(db.String(10), nullable=False)
    fee_type = db.Column(db.String(50), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    due_date = db.Column(db.String(20))
    academic_year = db.Column(db.String(10), nullable=False)


class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    fee_structure_id = db.Column(db.Integer, db.ForeignKey('fee_structure.id'), nullable=False)
    amount_paid = db.Column(db.Float, nullable=False)
    payment_date = db.Column(db.DateTime, default=datetime.utcnow)
    payment_mode = db.Column(db.String(30), nullable=False)
    transaction_id = db.Column(db.String(50), unique=True)
    receipt_number = db.Column(db.String(30), unique=True)
    status = db.Column(db.String(20), default='Paid')
    fee_structure = db.relationship('FeeStructure', backref='payments')


class Admin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    name = db.Column(db.String(100), nullable=False)


def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


def generate_receipt_number():
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    return f'REC{timestamp}'


def generate_transaction_id():
    import random
    import string
    chars = string.ascii_uppercase + string.digits
    return 'TXN' + ''.join(random.choices(chars, k=10))


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/student/login', methods=['GET', 'POST'])
def student_login():
    if request.method == 'POST':
        student_id = request.form['student_id']
        password = hash_password(request.form['password'])
        student = Student.query.filter_by(student_id=student_id, password=password).first()
        if student:
            session['student_id'] = student.id
            session['role'] = 'student'
            return redirect(url_for('student_dashboard'))
        return render_template('student_login.html', error='Invalid credentials')
    return render_template('student_login.html')


@app.route('/student/dashboard')
def student_dashboard():
    if session.get('role') != 'student':
        return redirect(url_for('student_login'))
    student = Student.query.get(session['student_id'])
    fees = FeeStructure.query.filter_by(grade=student.grade, academic_year='2024-25').all()
    paid_fee_ids = [p.fee_structure_id for p in student.payments if p.status == 'Paid']
    payments = Payment.query.filter_by(student_id=student.id).order_by(Payment.payment_date.desc()).all()
    return render_template('student_dashboard.html', student=student, fees=fees, paid_fee_ids=paid_fee_ids, payments=payments)


@app.route('/student/pay', methods=['POST'])
def pay_fee():
    if session.get('role') != 'student':
        return redirect(url_for('student_login'))
    student = Student.query.get(session['student_id'])
    fee_id = request.form['fee_id']
    payment_mode = request.form['payment_mode']
    fee = FeeStructure.query.get(fee_id)
    existing = Payment.query.filter_by(student_id=student.id, fee_structure_id=fee_id, status='Paid').first()
    if existing:
        return redirect(url_for('student_dashboard'))
    payment = Payment(
        student_id=student.id,
        fee_structure_id=fee.id,
        amount_paid=fee.amount,
        payment_mode=payment_mode,
        transaction_id=generate_transaction_id(),
        receipt_number=generate_receipt_number(),
        status='Paid'
    )
    db.session.add(payment)
    db.session.commit()
    return redirect(url_for('student_dashboard'))


@app.route('/receipt/<int:payment_id>')
def download_receipt(payment_id):
    if session.get('role') not in ['student', 'admin']:
        return redirect(url_for('student_login'))
    payment = Payment.query.get_or_404(payment_id)
    student = payment.student
    fee = payment.fee_structure

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40)
    elements = []
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle('title', fontSize=20, fontName='Helvetica-Bold', alignment=1, textColor=colors.HexColor('#1a3a5c'), spaceAfter=4)
    subtitle_style = ParagraphStyle('subtitle', fontSize=11, fontName='Helvetica', alignment=1, textColor=colors.HexColor('#555555'), spaceAfter=2)
    heading_style = ParagraphStyle('heading', fontSize=13, fontName='Helvetica-Bold', textColor=colors.HexColor('#1a3a5c'), spaceBefore=10, spaceAfter=4)
    normal_style = ParagraphStyle('normal', fontSize=10, fontName='Helvetica', textColor=colors.HexColor('#333333'))

    elements.append(Paragraph("GREENFIELD PUBLIC SCHOOL", title_style))
    elements.append(Paragraph("123 Education Lane, Knowledge City - 560001", subtitle_style))
    elements.append(Paragraph("Phone: +91-9876543210 | Email: info@greenfield.edu", subtitle_style))
    elements.append(Spacer(1, 0.1 * inch))

    divider_data = [['FEE PAYMENT RECEIPT']]
    divider_table = Table(divider_data, colWidths=[7.2 * inch])
    divider_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#1a3a5c')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.white),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 12),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(divider_table)
    elements.append(Spacer(1, 0.15 * inch))

    receipt_info = [
        [Paragraph('<b>Receipt No:</b>', normal_style), Paragraph(payment.receipt_number, normal_style),
         Paragraph('<b>Date:</b>', normal_style), Paragraph(payment.payment_date.strftime('%d %B %Y'), normal_style)],
        [Paragraph('<b>Transaction ID:</b>', normal_style), Paragraph(payment.transaction_id, normal_style),
         Paragraph('<b>Status:</b>', normal_style), Paragraph(f'<font color="green"><b>{payment.status}</b></font>', normal_style)],
    ]
    receipt_table = Table(receipt_info, colWidths=[1.4 * inch, 2.2 * inch, 1.2 * inch, 2.4 * inch])
    receipt_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f0f4f8')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc')),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(receipt_table)
    elements.append(Spacer(1, 0.15 * inch))

    elements.append(Paragraph("Student Details", heading_style))
    student_info = [
        ['Student Name', student.name, 'Student ID', student.student_id],
        ['Grade & Section', f'{student.grade} - {student.section}', 'Parent Name', student.parent_name or '-'],
        ['Email', student.email, 'Phone', student.phone or '-'],
    ]
    student_table = Table(student_info, colWidths=[1.5 * inch, 2.2 * inch, 1.5 * inch, 2.0 * inch])
    student_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (2, 0), (2, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9.5),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#dddddd')),
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e8eef4')),
        ('BACKGROUND', (2, 0), (2, -1), colors.HexColor('#e8eef4')),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(student_table)
    elements.append(Spacer(1, 0.15 * inch))

    elements.append(Paragraph("Fee Details", heading_style))
    fee_data = [
        ['Fee Type', 'Academic Year', 'Due Date', 'Payment Mode', 'Amount'],
        [fee.fee_type, fee.academic_year, fee.due_date or '-', payment.payment_mode, f'Rs. {fee.amount:,.2f}'],
        ['', '', '', 'Total Paid', f'Rs. {payment.amount_paid:,.2f}'],
    ]
    fee_table = Table(fee_data, colWidths=[1.6 * inch, 1.4 * inch, 1.2 * inch, 1.5 * inch, 1.5 * inch])
    fee_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a3a5c')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTNAME', (3, 2), (4, 2), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9.5),
        ('ALIGN', (4, 0), (4, -1), 'RIGHT'),
        ('ALIGN', (3, 2), (4, 2), 'RIGHT'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc')),
        ('BACKGROUND', (0, 1), (-1, 1), colors.HexColor('#f7f9fb')),
        ('BACKGROUND', (3, 2), (4, 2), colors.HexColor('#d4edda')),
        ('TOPPADDING', (0, 0), (-1, -1), 7),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(fee_table)
    elements.append(Spacer(1, 0.3 * inch))

    footer_data = [['This is a computer-generated receipt and does not require a signature.']]
    footer_table = Table(footer_data, colWidths=[7.2 * inch])
    footer_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#fff3cd')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#856404')),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica-Oblique'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('TOPPADDING', (0, 0), (-1, -1), 7),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
    ]))
    elements.append(footer_table)

    doc.build(elements)
    buffer.seek(0)
    return send_file(buffer, as_attachment=True, download_name=f'Receipt_{payment.receipt_number}.pdf', mimetype='application/pdf')


@app.route('/student/logout')
def student_logout():
    session.clear()
    return redirect(url_for('index'))


@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = hash_password(request.form['password'])
        admin = Admin.query.filter_by(username=username, password=password).first()
        if admin:
            session['admin_id'] = admin.id
            session['role'] = 'admin'
            return redirect(url_for('admin_dashboard'))
        return render_template('admin_login.html', error='Invalid credentials')
    return render_template('admin_login.html')


@app.route('/admin/dashboard')
def admin_dashboard():
    if session.get('role') != 'admin':
        return redirect(url_for('admin_login'))
    students = Student.query.all()
    fees = FeeStructure.query.all()
    payments = Payment.query.order_by(Payment.payment_date.desc()).limit(10).all()
    total_collected = db.session.query(db.func.sum(Payment.amount_paid)).filter_by(status='Paid').scalar() or 0
    total_students = Student.query.count()
    return render_template('admin_dashboard.html', students=students, fees=fees, payments=payments, total_collected=total_collected, total_students=total_students)


@app.route('/admin/add_student', methods=['POST'])
def add_student():
    if session.get('role') != 'admin':
        return redirect(url_for('admin_login'))
    data = request.form
    existing = Student.query.filter_by(student_id=data['student_id']).first()
    if existing:
        students = Student.query.all()
        fees = FeeStructure.query.all()
        payments = Payment.query.order_by(Payment.payment_date.desc()).limit(10).all()
        total_collected = db.session.query(db.func.sum(Payment.amount_paid)).filter_by(status='Paid').scalar() or 0
        total_students = Student.query.count()
        return render_template('admin_dashboard.html', students=students, fees=fees, payments=payments, total_collected=total_collected, total_students=total_students, error='Student ID already exists')
    student = Student(
        student_id=data['student_id'],
        name=data['name'],
        email=data['email'],
        password=hash_password(data['password']),
        grade=data['grade'],
        section=data['section'],
        parent_name=data.get('parent_name', ''),
        phone=data.get('phone', '')
    )
    db.session.add(student)
    db.session.commit()
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/delete_student/<int:student_id>', methods=['POST'])
def delete_student(student_id):
    if session.get('role') != 'admin':
        return redirect(url_for('admin_login'))
    student = Student.query.get_or_404(student_id)
    Payment.query.filter_by(student_id=student.id).delete()
    db.session.delete(student)
    db.session.commit()
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/add_fee', methods=['POST'])
def add_fee():
    if session.get('role') != 'admin':
        return redirect(url_for('admin_login'))
    data = request.form
    fee = FeeStructure(
        grade=data['grade'],
        fee_type=data['fee_type'],
        amount=float(data['amount']),
        due_date=data.get('due_date', ''),
        academic_year=data.get('academic_year', '2024-25')
    )
    db.session.add(fee)
    db.session.commit()
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/delete_fee/<int:fee_id>', methods=['POST'])
def delete_fee(fee_id):
    if session.get('role') != 'admin':
        return redirect(url_for('admin_login'))
    fee = FeeStructure.query.get_or_404(fee_id)
    db.session.delete(fee)
    db.session.commit()
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/logout')
def admin_logout():
    session.clear()
    return redirect(url_for('index'))


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        if not Admin.query.first():
            admin = Admin(username='admin', password=hash_password('admin123'), name='School Administrator')
            db.session.add(admin)
            db.session.commit()
    app.run(debug=True)
