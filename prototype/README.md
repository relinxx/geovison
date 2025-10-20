# GeoVision - AI-powered GIS-based Urban Planning Tool

A modern React-based prototype for an AI-powered urban planning system, designed for university Final Year Project (FYP) presentation.

## 🎯 Project Overview

GeoVision is a comprehensive urban planning tool that leverages AI and GIS technology to generate optimized land-use plans. This prototype demonstrates approximately 20% completion milestone with fully functional navigation, professional UI design, and placeholder functionality.

## 🚀 Features

- **Landing Page** - Professional introduction with gradient design
- **Authentication** - Login page with role-based access (Admin, Urban Planner, GIS Analyst)
- **Dashboard** - Overview with statistics and quick actions
- **Input Parameters** - Form for configuring planning parameters and data upload
- **AI Plan Generation** - Display of AI-generated urban planning options
- **Plan Comparison** - Side-by-side comparison of multiple plans
- **Reports** - Project reports with export functionality
- **User Management** - Admin panel for managing users (Admin only)

## 🛠️ Tech Stack

- **React 18** - UI library
- **Vite** - Build tool and dev server
- **React Router DOM** - Client-side routing
- **Tailwind CSS** - Utility-first CSS framework
- **Lucide React** - Icon library
- **Framer Motion** - Animation library

## 📦 Installation

1. Navigate to the prototype directory:
```bash
cd prototype
```

2. Install dependencies:
```bash
npm install
```

3. Start the development server:
```bash
npm run dev
```

4. Open your browser and visit:
```
http://localhost:5173
```

## 🗺️ Routes

- `/` - Landing page
- `/login` - Login page
- `/dashboard` - Main dashboard
- `/parameters` - Input planning parameters
- `/plans` - AI-generated plans
- `/compare` - Compare plans
- `/reports` - Project reports
- `/users` - User management (Admin)

## 🎨 Design Theme

The application uses a clean, professional design with:
- Soft gradients of blue and teal
- Glassmorphism effects
- Smooth animations with Framer Motion
- Responsive layout for all screen sizes
- Modern dashboard-style interface

## 📁 Project Structure

```
prototype/
├── src/
│   ├── components/
│   │   ├── ui/           # Reusable UI components
│   │   ├── Navbar.jsx    # Top navigation bar
│   │   ├── Sidebar.jsx   # Collapsible sidebar
│   │   └── MapPlaceholder.jsx
│   ├── pages/            # All route pages
│   ├── lib/
│   │   └── utils.js      # Utility functions
│   ├── App.jsx           # Main app with routing
│   ├── main.jsx          # Entry point
│   └── index.css         # Global styles
├── index.html
├── package.json
├── vite.config.js
└── tailwind.config.js
```

## 🔧 Build Commands

- `npm run dev` - Start development server
- `npm run build` - Build for production
- `npm run preview` - Preview production build
- `npm run lint` - Run ESLint

## 📝 Notes

- This is a prototype with placeholder functionality
- No backend integration yet
- Login accepts any credentials and navigates to dashboard
- All data is static/mock data
- Export and upload buttons are non-functional placeholders
- GIS integration is represented by placeholder components

## 🎓 FYP Presentation

This prototype demonstrates:
- ✅ Complete UI/UX design
- ✅ Navigation and routing system
- ✅ Component architecture
- ✅ Design consistency
- ✅ Professional presentation-ready interface

## 📄 License

This project is created for educational purposes as part of a university Final Year Project.

## 👥 Contributors

- [Your Name] - Developer

---

**GeoVision** - Transforming urban planning with AI and GIS technology
