import { ArrowRight, Layers } from "lucide-react";
import { Link, useLocation } from "react-router-dom";
import { useTranslation } from "react-i18next";

import CategoryIcon from "../components/CategoryIcon";
import { categories as bundledCategories } from "../data/servicesData";
import { useServices } from "../hooks/useServices";
import { slugify } from "../utils/slugify";

export default function Services() {
  const { t } = useTranslation();
  const { hash } = useLocation();
  const { data } = useServices();
  const categories = data?.categories ?? bundledCategories;
  const serviceCount = categories.reduce((total, category) => total + category.services.length, 0);

  return (
    <div className="mx-auto grid max-w-7xl items-start gap-8 px-4 py-6 sm:px-6 sm:py-9 lg:grid-cols-[18rem_minmax(0,1fr)] lg:gap-10 xl:gap-14">
      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm lg:sticky lg:top-36 dark:border-slate-700 dark:bg-slate-800">
        <div className="bg-linear-to-br from-indigo-950 to-indigo-800 p-5 text-white sm:p-6">
          <div className="mb-3 flex items-center gap-2 text-sm font-medium text-indigo-100">
            <Layers size={16} aria-hidden="true" />
            {serviceCount} {t("services_available")}
          </div>
          <h1 className="text-3xl leading-tight font-bold tracking-tight">{t("services_title")}</h1>
          <p className="mt-2 text-sm leading-relaxed text-indigo-100">{t("services_desc")}</p>
        </div>
        {categories.length > 0 && (
          <nav aria-label={t("all_categories")} className="grid gap-1 p-2 sm:grid-cols-2 lg:grid-cols-1">
            {categories.map((category) => {
              const target = `#${slugify(category.title)}`;
              return (
                <a
                  key={category.title}
                  href={target}
                  aria-current={hash === target ? "location" : undefined}
                  className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-indigo-500 aria-current:bg-indigo-50 aria-current:text-indigo-800 dark:text-slate-200 dark:hover:bg-slate-700 dark:aria-current:bg-indigo-950 dark:aria-current:text-indigo-200"
                >
                  <CategoryIcon id={category.id} size={17} className="grid size-8 shrink-0 place-items-center rounded-lg" />
                  {t(category.title)}
                  <span className="ms-auto text-xs tabular-nums text-slate-500 dark:text-slate-300">{category.services.length}</span>
                </a>
              );
            })}
          </nav>
        )}
      </div>

      <div className="min-w-0 space-y-8">
        {categories.map((category) => (
          <section
            key={category.title}
            aria-labelledby={slugify(category.title)}
            className="space-y-3"
          >
            <h2 id={slugify(category.title)} tabIndex={-1} className="flex scroll-mt-40 items-center gap-3 text-xl font-bold tracking-tight text-slate-900 sm:text-2xl dark:text-white">
              <CategoryIcon id={category.id} size={21} className="grid size-10 shrink-0 place-items-center rounded-xl" />
              {t(category.title)}
            </h2>
            <ul className="grid gap-2 sm:grid-cols-2">
              {category.services.map((service) => (
                <li key={service.name}>
                  <Link
                    to={`/checklist/${slugify(service.name)}`}
                    className="group flex h-full items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3.5 hover:border-indigo-400 hover:bg-indigo-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600 dark:border-slate-700 dark:bg-slate-800 dark:hover:border-indigo-500 dark:hover:bg-slate-700"
                  >
                    <span>
                      <span className="block font-semibold text-slate-900 dark:text-white">{t(service.name)}</span>
                      <span className="mt-0.5 block text-sm leading-snug text-slate-600 dark:text-slate-300">{t(service.desc)}</span>
                    </span>
                    <ArrowRight size={17} aria-hidden="true" className="shrink-0 text-slate-400 group-hover:text-indigo-600 dark:group-hover:text-indigo-300" />
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        ))}
        {categories.length === 0 && <p>{t("home_no_categories")}</p>}
      </div>
    </div>
  );
}
