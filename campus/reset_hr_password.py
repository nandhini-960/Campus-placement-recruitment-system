# reset_hr_password.py
from app import app, db
from models import User

with app.app_context():
    # Find the HR user
    hr = User.query.filter_by(id_number='HR001').first()
    
    if hr:
        print(f"Found HR user: {hr.name} (ID: {hr.user_id})")
        print(f"Current password hash: {hr.password_hash}")
        
        # Reset password
        hr.set_password('HR001')
        db.session.commit()
        
        print("✅ Password reset successfully!")
        print(f"New password hash: {hr.password_hash}")
        
        # Verify it works
        if hr.check_password('HR001'):
            print("✅ Password verification successful!")
        else:
            print("❌ Password verification failed!")
    else:
        print("❌ HR user not found. Creating new HR user...")
        hr = User(
            name='HR Manager',
            id_number='HR001',
            email='hr@techcorp.com',
            phone='9876543211',
            position='HR',
            company_name='TechCorp Solutions',
            company_address='Bangalore, Karnataka',
            is_active=True
        )
        hr.set_password('HR001')
        db.session.add(hr)
        db.session.commit()
        print("✅ HR user created successfully!")
    
    # Verify the user exists and password works
    verify_user = User.query.filter_by(id_number='HR001').first()
    if verify_user and verify_user.check_password('HR001'):
        print("\n✅ HR login credentials verified:")
        print(f"   ID: HR001")
        print(f"   Password: HR001")
        print(f"   Name: {verify_user.name}")
        print(f"   Position: {verify_user.position}")
    else:
        print("\n❌ HR login verification failed!")