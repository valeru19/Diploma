import { useAuth } from "@/auth/AuthContext";



export function StudentHomePage() {

  const { session } = useAuth();



  return (

    <div className="card">

      <h2>Здравствуйте{session?.full_name ? `, ${session.full_name}` : ""}</h2>

      {session?.study_group && <p className="muted">Группа: {session.study_group}</p>}

      <p className="auth-hint">

        Выберите раздел в меню выше: заказ справки, просмотр заявок или справочная информация.

      </p>

    </div>

  );

}


