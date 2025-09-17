# Security Configuration

This application requires the following environment variables to be set before starting:

## Required Environment Variables

1. **SESSION_SECRET**: A secure random string used for session encryption
   - Example: `export SESSION_SECRET="your-secure-session-secret-here"`
   - Use a strong, randomly generated key (minimum 32 characters)

2. **ADMIN_PASSWORD**: The password for admin access
   - Example: `export ADMIN_PASSWORD="your-strong-admin-password"`
   - Use a complex password with letters, numbers, and special characters

3. **ADMIN_EMPLOYEE_ID**: The employee ID that has admin privileges
   - Example: `export ADMIN_EMPLOYEE_ID="EMP001"`
   - Must match an existing employee ID in the database

## Setting Environment Variables

To run the application with proper security:

```bash
export SESSION_SECRET="your-secure-session-secret"
export ADMIN_PASSWORD="your-strong-admin-password" 
export ADMIN_EMPLOYEE_ID="EMP001"
python app.py
```

## Security Features Implemented

- ✅ No hardcoded default passwords or secrets
- ✅ Application aborts if environment variables are missing
- ✅ Secure session cookie configuration
- ✅ Case-insensitive admin employee ID handling
- ✅ Clear error messages for missing configuration

## Important Notes

- The application will NOT start without these environment variables
- This prevents accidental deployment with weak default credentials
- All security-sensitive values must be configured externally