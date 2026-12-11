with open('templates/add_parts.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Исправляем шаблонные строки ${} на конкатенацию в функциях load*Table
# Заменяем '${b.id}' на b.id и т.д. - используем простую замену на правильный формат

# Функции load*Table используют одинарные кавычки с ${} - нужно заменить на обратные кавычки или конкатенацию
# Проще всего заменить паттерны типа '${b.id}' на "' + b.id + '"

import re

# Заменяем все вхождения ${variable} в tr.innerHTML строках на конкатенацию
# Это сложно сделать регуляркой надежно, поэтому просто заменим наиболее проблемные части

# Заменяем oдинарные кавычки вокруг ${} на конкатенацию
# Паттерн: '\\'${variable}\\' -> "' + variable + '"

content = content.replace("\\'${b.id}\\'", "' + b.id + '")
content = content.replace("\\'${b.name}\\'", "' + b.name + '")
content = content.replace("\\'${b.country || \"\"}\\'", "' + (b.country || '') + '")
content = content.replace("\\'${m.id}\\'", "' + m.id + '")
content = content.replace("\\'${m.name}\\'", "' + m.name + '")
content = content.replace("\\'${m.production_years || \"\"}\\'", "' + (m.production_years || '') + '")
content = content.replace("\\'${c.id}\\'", "' + c.id + '")
content = content.replace("\\'${c.category_name}\\'", "' + c.category_name + '")
content = content.replace("\\'${c.description || \"\"}\\'", "' + (c.description || '') + '")
content = content.replace("\\'${m.name}\\'", "' + m.name + '")  # manufacturers
content = content.replace("\\'${m.country || \"\"}\\'", "' + (m.country || '') + '")
content = content.replace("\\'${p.id}\\'", "' + p.id + '")
content = content.replace("\\'${p.part_number}\\'", "' + p.part_number + '")
content = content.replace("\\'${p.description || \"\"}\\'", "' + (p.description || '') + '")
content = content.replace("\\'${c.compatibility_notes || \"\"}\\'", "' + (c.compatibility_notes || '') + '")

# Также нужно заменить оставшиеся ${} которые не в кавычках (в начале/конце строк)
# Например '<td>${b.id}</td>' -> '<td>' + b.id + '</td>'
content = content.replace('<td>${b.id}</td>', "<td>' + b.id + '</td>")
content = content.replace('<td>${b.name}</td>', "<td>' + b.name + '</td>")
content = content.replace('<td>${b.country || "-"}</td>', "<td>' + (b.country || '-') + '</td>")
content = content.replace('<td>${m.id}</td>', "<td>' + m.id + '</td>")
content = content.replace('<td>${m.brand || "-"}</td>', "<td>' + (m.brand || '-') + '</td>")
content = content.replace('<td>${m.name}</td>', "<td>' + m.name + '</td>")
content = content.replace('<td>${m.production_years || "-"}</td>', "<td>' + (m.production_years || '-') + '</td>")
content = content.replace('<td>${c.id}</td>', "<td>' + c.id + '</td>")
content = content.replace('<td>${c.category_name}</td>', "<td>' + c.category_name + '</td>")
content = content.replace('<td>${c.description || "-"}</td>', "<td>' + (c.description || '-') + '</td>")
content = content.replace('<td>${m.name}</td>', "<td>' + m.name + '</td>")  # manufacturers - дубль, но ок
content = content.replace('<td>${m.country || "-"}</td>', "<td>' + (m.country || '-') + '</td>")
content = content.replace('<td>${m.quality_rating || "-"}</td>', "<td>' + (m.quality_rating || '-') + '</td>")
content = content.replace('<td>${p.id}</td>', "<td>' + p.id + '</td>")
content = content.replace('<td>${p.part_number}</td>', "<td>' + p.part_number + '</td>")
content = content.replace('<td>${p.name}</td>', "<td>' + p.name + '</td>")
content = content.replace('<td>${p.category_id}</td>', "<td>' + p.category_id + '</td>")
content = content.replace('<td>${p.price}</td>', "<td>' + p.price + '</td>")
content = content.replace('<td>${p.quantity_in_stock}</td>', "<td>' + p.quantity_in_stock + '</td>")
content = content.replace('<td>${c.id}</td>', "<td>' + c.id + '</td>")  # compatibility - дубль
content = content.replace('<td>${c.part_id}</td>', "<td>' + c.part_id + '</td>")
content = content.replace('<td>${c.car_model_id}</td>', "<td>' + c.car_model_id + '</td>")
content = content.replace('<td>${c.compatibility_notes || "-"}</td>', "<td>' + (c.compatibility_notes || '-') + '</td>")
content = content.replace('<td>${c.installation_complexity}</td>', "<td>' + c.installation_complexity + '</td>")

# Теперь нужно обернуть整个 innerHTML в обратные кавычки или использовать конкатенацию для всего
# Проще заменить tr.innerHTML = '...' на tr.innerHTML = \`...\` (обратные кавычки)
# Но это сложно. Вместо этого заменим начальную и конечную одинарную кавычку на обратные

content = content.replace("tr.innerHTML = '<td>", "tr.innerHTML = `<td")
content = content.replace("</td>';", "</td>`;")

with open('templates/add_parts.html', 'w', encoding='utf-8') as f:
    f.write(content)

print("HTML templates fixed")