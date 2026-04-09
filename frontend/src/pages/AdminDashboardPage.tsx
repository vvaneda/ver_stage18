import RoleLayout from "../components/RoleLayout";

export default function AdminDashboardPage() {
  return (
    <RoleLayout title="Кабинет администратора">
      <p className="text-sm text-slate-700">
        Это базовая административная страница. Здесь будут настройки и управление платформой.
      </p>
    </RoleLayout>
  );
}
