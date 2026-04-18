import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import ProtectedRoute from "./components/ProtectedRoute";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { dashboardPathByRole } from "./lib/role";
import AdminDashboardPage from "./pages/AdminDashboardPage";
import CoursesPage from "./pages/CoursesPage";
import LandingPage from "./pages/LandingPage";
import LessonPage from "./pages/LessonPage";
import LoginPage from "./pages/LoginPage";
import ProfilePage from "./pages/ProfilePage";
import RegisterPage from "./pages/RegisterPage";
import StudentDashboardPage from "./pages/StudentDashboardPage";
import StudentShopPage from "./pages/StudentShopPage";
import StudentAchievementsPage from "./pages/StudentAchievementsPage";
import TeacherDashboardPage from "./pages/TeacherDashboardPage";
import TeacherSubmissionsPage from "./pages/TeacherSubmissionsPage";

function PublicOnly({ children }: { children: JSX.Element }) {
  const { user, initializing } = useAuth();

  if (initializing) {
    return <p className="p-6">Загрузка...</p>;
  }

  if (user) {
    return <Navigate to={dashboardPathByRole(user.role)} replace />;
  }

  return children;
}

function RoleHomeRedirect() {
  const { user } = useAuth();

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  return <Navigate to={dashboardPathByRole(user.role)} replace />;
}

function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route
        path="/login"
        element={
          <PublicOnly>
            <LoginPage />
          </PublicOnly>
        }
      />
      <Route
        path="/register"
        element={
          <PublicOnly>
            <RegisterPage />
          </PublicOnly>
        }
      />

      <Route
        path="/app"
        element={
          <ProtectedRoute>
            <RoleHomeRedirect />
          </ProtectedRoute>
        }
      />

      <Route
        path="/dashboard/student"
        element={
          <ProtectedRoute roles={["student"]}>
            <StudentDashboardPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/dashboard/student/achievements"
        element={
          <ProtectedRoute roles={["student"]}>
            <StudentAchievementsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/dashboard/student/shop"
        element={
          <ProtectedRoute roles={["student"]}>
            <StudentShopPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/dashboard/teacher"
        element={
          <ProtectedRoute roles={["teacher"]}>
            <TeacherDashboardPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/dashboard/admin"
        element={
          <ProtectedRoute roles={["admin"]}>
            <AdminDashboardPage />
          </ProtectedRoute>
        }
      />

      <Route
        path="/teacher/submissions"
        element={
          <ProtectedRoute roles={["teacher"]}>
            <TeacherSubmissionsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/profile"
        element={
          <ProtectedRoute>
            <ProfilePage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/courses"
        element={
          <ProtectedRoute>
            <CoursesPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/lessons/:lessonId"
        element={
          <ProtectedRoute>
            <LessonPage />
          </ProtectedRoute>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}
