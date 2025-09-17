# RidePool Prototype

## Overview

RidePool Prototype is a corporate ride-sharing web application built with Flask that enables employees to share rides with colleagues. The system supports two primary user roles: drivers who can post available rides and riders who can search and request to join those rides. The application facilitates internal carpooling within an organization, helping employees coordinate transportation while reducing costs and environmental impact.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Frontend Architecture
- **Template Engine**: Jinja2 templates with Bootstrap 5.3.2 for responsive UI
- **Design Pattern**: Server-side rendered pages using Flask's render_template
- **Styling**: Bootstrap CSS framework with custom CSS for enhanced user experience
- **Branding**: Hexaware corporate logo integrated in navigation bar
- **Icons**: Bootstrap Icons for consistent visual elements
- **Interactive Elements**: Form-based interactions with real-time cost calculation and status indicators

### Backend Architecture
- **Framework**: Flask web framework with Python
- **Architecture Pattern**: Model-View-Controller (MVC) pattern
- **Session Management**: Flask sessions for user authentication and state management
- **Database Access**: SQLite with custom connection management using Flask's application context
- **Error Handling**: Flash messages for user feedback and form validation

### Data Storage
- **Database**: SQLite for lightweight, file-based data persistence
- **Schema Design**: Relational design with three core tables:
  - `users`: Employee information and roles
  - `journeys`: Ride postings with route, timing, and cost details  
  - `ride_requests`: Junction table linking riders to specific journeys with approval workflow
- **Connection Pattern**: Application context-based connection management with automatic cleanup

### Authentication & Authorization
- **Authentication**: Employee ID-based login system without traditional passwords
- **Session Management**: Server-side sessions with configurable secret key
- **Role-Based Access**: Dynamic role switching (driver/rider) per login session
- **Authorization**: Route-level access control based on user roles and ownership

### Business Logic Features
- **Ride Posting**: Drivers can create journeys with flexible cost-sharing options (free, fuel split, fixed amount)
- **Request Management**: Approval workflow for ride requests with pending/approved/rejected states
- **Dashboard Views**: Role-specific interfaces showing relevant information and actions
- **Real-time Updates**: Pending request notifications and status tracking

## External Dependencies

### Frontend Libraries
- **Bootstrap 5.3.2**: CSS framework for responsive design and UI components
- **Bootstrap Icons 1.11.1**: Icon library for consistent visual elements

### Backend Dependencies
- **Flask**: Core web framework for Python
- **SQLite3**: Built-in Python database interface (no external database server required)

### Development Environment
- **Session Secret**: Configurable via environment variable `SESSION_SECRET` with fallback default
- **Database File**: Local SQLite file (`ridepool.db`) for data persistence

### Notable Architecture Decisions
- **Lightweight Database**: SQLite chosen for prototype simplicity and zero-configuration deployment
- **No External Authentication**: Employee ID system chosen to simulate corporate directory integration
- **Session-Based State**: Server-side sessions for security while maintaining simplicity
- **Role Flexibility**: Users can switch between driver/rider roles per session rather than fixed assignments