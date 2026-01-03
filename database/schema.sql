-- PMC Learners Profile Tracker - Supabase Database Schema
-- Run these SQL statements in your Supabase SQL Editor

-- =====================================================
-- USERS TABLE
-- =====================================================
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password VARCHAR(255) NOT NULL,
    role VARCHAR(50) DEFAULT 'student' CHECK (role IN ('admin', 'coordinator', 'student')),
    department VARCHAR(100),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- =====================================================
-- STUDENTS TABLE
-- =====================================================
CREATE TABLE IF NOT EXISTS students (
    id SERIAL PRIMARY KEY,
    student_id VARCHAR(50) UNIQUE NOT NULL,
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255),
    phone VARCHAR(20),
    department VARCHAR(100) NOT NULL,
    batch VARCHAR(20),
    section VARCHAR(10),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- =====================================================
-- CRITERIA TABLE
-- =====================================================
CREATE TABLE IF NOT EXISTS criteria (
    id SERIAL PRIMARY KEY,
    code VARCHAR(20) UNIQUE NOT NULL,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    evidence_required TEXT,
    max_points INTEGER DEFAULT 10,
    category VARCHAR(100),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- =====================================================
-- ACTIVITIES TABLE
-- =====================================================
CREATE TABLE IF NOT EXISTS activities (
    id SERIAL PRIMARY KEY,
    student_id INTEGER REFERENCES students(id) ON DELETE CASCADE,
    criterion VARCHAR(50) NOT NULL,
    activity_date DATE NOT NULL,
    activity_name VARCHAR(255) NOT NULL,
    mentor_name VARCHAR(255),
    description TEXT,
    evidence_type VARCHAR(50) NOT NULL,
    evidence_link TEXT,
    evidence_file TEXT,
    academic_year VARCHAR(20),
    status VARCHAR(20) DEFAULT 'pending' CHECK (status IN ('pending', 'verified', 'rejected')),
    remarks TEXT,
    submitted_by INTEGER REFERENCES users(id),
    verified_by INTEGER REFERENCES users(id),
    verified_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- =====================================================
-- INDEXES FOR BETTER PERFORMANCE
-- =====================================================
CREATE INDEX IF NOT EXISTS idx_students_department ON students(department);
CREATE INDEX IF NOT EXISTS idx_students_student_id ON students(student_id);
CREATE INDEX IF NOT EXISTS idx_activities_status ON activities(status);
CREATE INDEX IF NOT EXISTS idx_activities_student_id ON activities(student_id);
CREATE INDEX IF NOT EXISTS idx_activities_criterion ON activities(criterion);
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);

-- =====================================================
-- INSERT DEFAULT ADMIN USER
-- Password: admin123 (change in production!)
-- =====================================================
INSERT INTO users (name, email, password, role, department)
VALUES ('Admin User', 'admin@pmc.edu', 'admin123', 'admin', 'Administration')
ON CONFLICT (email) DO NOTHING;

-- =====================================================
-- SAMPLE CRITERIA (Add your own criteria via the app)
-- =====================================================
-- Criteria can be added through the Admin panel

-- =====================================================
-- INSERT SAMPLE STUDENTS (Optional)
-- =====================================================
INSERT INTO students (student_id, name, email, department, batch, section) VALUES
('CSE2024001', 'Rahul Kumar', 'rahul@student.pmc.edu', 'CSE', '2024-28', 'A'),
('CSE2024002', 'Priya Singh', 'priya@student.pmc.edu', 'CSE', '2024-28', 'A'),
('CSBS2024001', 'Amit Sharma', 'amit@student.pmc.edu', 'CSBS', '2024-28', 'A'),
('AIDS2024001', 'Sneha Patel', 'sneha@student.pmc.edu', 'AI&DS', '2024-28', 'A'),
('MCA2024001', 'Ravi Verma', 'ravi@student.pmc.edu', 'MCA', '2024-26', 'A')
ON CONFLICT (student_id) DO NOTHING;

-- =====================================================
-- RLS (Row Level Security) Policies - Optional
-- Enable if you want more security
-- =====================================================
-- ALTER TABLE users ENABLE ROW LEVEL SECURITY;
-- ALTER TABLE students ENABLE ROW LEVEL SECURITY;
-- ALTER TABLE activities ENABLE ROW LEVEL SECURITY;
-- ALTER TABLE criteria ENABLE ROW LEVEL SECURITY;

-- =====================================================
-- DEPARTMENTS TABLE
-- =====================================================
CREATE TABLE IF NOT EXISTS departments (
    id SERIAL PRIMARY KEY,
    code VARCHAR(20) UNIQUE NOT NULL,
    name VARCHAR(255) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Insert default engineering departments
INSERT INTO departments (code, name) VALUES
('CSE', 'Computer Science & Engineering'),
('CSBS', 'Computer Science & Business Systems'),
('AIDS', 'Artificial Intelligence & Data Science'),
('AIML', 'Artificial Intelligence & Machine Learning'),
('IT', 'Information Technology'),
('ECE', 'Electronics & Communication Engineering'),
('EEE', 'Electrical & Electronics Engineering'),
('MECH', 'Mechanical Engineering'),
('CIVIL', 'Civil Engineering'),
('AUTO', 'Automobile Engineering'),
('BME', 'Biomedical Engineering'),
('CHEM', 'Chemical Engineering'),
('AERO', 'Aeronautical Engineering')
ON CONFLICT (code) DO NOTHING;

-- =====================================================
-- GRANT PERMISSIONS
-- =====================================================
-- Grant permissions if using service role key
GRANT ALL ON users TO authenticated;
GRANT ALL ON students TO authenticated;
GRANT ALL ON activities TO authenticated;
GRANT ALL ON criteria TO authenticated;
GRANT ALL ON departments TO authenticated;

GRANT USAGE, SELECT ON SEQUENCE users_id_seq TO authenticated;
GRANT USAGE, SELECT ON SEQUENCE students_id_seq TO authenticated;
GRANT USAGE, SELECT ON SEQUENCE activities_id_seq TO authenticated;
GRANT USAGE, SELECT ON SEQUENCE criteria_id_seq TO authenticated;
GRANT USAGE, SELECT ON SEQUENCE departments_id_seq TO authenticated;
