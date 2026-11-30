
import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import { useTranslation } from "react-i18next";
import CategoryIcon from "./CategoryIcon";

export default function CategoryCard({ category }) {
  const { t } = useTranslation();

  const count = category.services?.length ?? 0;

  return (
    <Link
      to={`/?category=${encodeURIComponent(category.id)}#selected-services`}
      className="sh-category-card"
      aria-label={`${t(category.title)}, ${count} ${t("home_services")}`}
    >
      <CategoryIcon id={category.id} className="sh-category-icon" />

      <h3>{t(category.title)}</h3>

      <p>
        {count} {t("home_services")}
      </p>

      <ArrowRight
        className="sh-category-arrow"
        size={20}
        aria-hidden="true"
      />
    </Link>
  );
}
