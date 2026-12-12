-- datos inline para tener algo que explorar
select * from (values
  (1, 'Paraguay', 'Sudamérica', 7.4),
  (2, 'Argentina', 'Sudamérica', 46.0),
  (3, 'España', 'Europa', 48.0)
) as t(id, nombre, region, poblacion_millones)
