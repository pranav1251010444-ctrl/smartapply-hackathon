import { Car, FileText, IdCard, Landmark } from "lucide-react";

const designs = {
  "identity-civil": [IdCard, "blue"],
  "licenses-transport": [Car, "orange"],
  "exam-forms": [FileText, "green"],
  "govt-schemes": [Landmark, "violet"],
};

export default function CategoryIcon({ id, size = 25, className = "" }) {
  const [Icon, tone] = designs[id] ?? [FileText, "blue"];
  return (
    <span aria-hidden="true" className={`sh-tone-${tone} ${className}`}>
      <Icon size={size} strokeWidth={1.8} />
    </span>
  );
}
