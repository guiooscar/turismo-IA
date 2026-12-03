export const EDITORIAL_INSPIRATIONS = [
  {
    id: 'insp-candelaria',
    region: 'Bogotá · Medio día',
    title: 'Centro histórico, museos y atardecer en Monserrate',
    caption:
      'Camina por calles coloniales, prueba café colombiano y sube al mirador al caer la tarde.',
    image:
      'https://images.unsplash.com/photo-1568632234157-ce7aecd03d0d?auto=format&fit=crop&w=1000&q=80',
    preset: {
      description:
        'Quiero hacer un recorrido cultural y gastronómico de medio día por el centro histórico de Bogotá, visitando algún museo emblemático, tomando café especial y cerrando en un mirador al atardecer.',
      currentLocation: 'Centro Internacional, Bogotá',
      budget: '$180.000 COP',
      availableTime: '6 horas',
      interests: 'Historia, Café, Miradores, Gastronomía',
    },
  },
  {
    id: 'insp-caribe',
    region: 'Cartagena · 5 horas',
    title: 'Murallas al atardecer, cafés y cena frente al mar',
    caption:
      'Un paseo tranquilo a pie entre plazas históricas, librerías y cocina caribeña.',
    image:
      'https://images.unsplash.com/photo-1583531352515-8884af319dc1?auto=format&fit=crop&w=900&q=80',
    preset: {
      description:
        'Quiero caminar por el Centro Histórico y Getsemaní en Cartagena, conocer plazas coloniales, tomar algo refrescante y cenar viendo el atardecer.',
      currentLocation: 'Torre del Reloj, Cartagena',
      budget: '$240.000 COP',
      availableTime: '5 horas',
      interests: 'Historia, Gastronomía, Miradores',
    },
  },
  {
    id: 'insp-cafetero',
    region: 'Salento, Quindío · Día completo',
    title: 'Senderos de palma de cera y finca cafetera',
    caption:
      'Aire puro de montaña, almuerzo típico y recorrido guiado por cultivos de café.',
    image:
      'https://images.unsplash.com/photo-1501785888041-af3ef285b470?auto=format&fit=crop&w=900&q=80',
    preset: {
      description:
        'Quiero pasar el día en Salento haciendo una caminata suave entre naturaleza, almorzar comida típica de la región y conocer una finca cafetera.',
      currentLocation: 'Plaza Principal de Salento, Quindío',
      budget: '$190.000 COP',
      availableTime: '7 horas',
      interests: 'Naturaleza, Café, Gastronomía',
    },
  },
]

export const INITIAL_DOCUMENTS = [
  {
    id: 'doc-demo-1',
    name: 'guia_patrimonio_bogota_2026.pdf',
    type: 'PDF',
    sizeLabel: '1.4 MB',
    status: 'Demo precargado',
    isDemo: true,
    uploadedAt: '16:30:12',
  },
  {
    id: 'doc-demo-2',
    name: 'tarifas_museos_y_teleferico.csv',
    type: 'CSV',
    sizeLabel: '48 KB',
    status: 'Demo precargado',
    isDemo: true,
    uploadedAt: '16:31:05',
  },
  {
    id: 'doc-demo-3',
    name: 'recomendaciones_gastronomicas_centro.txt',
    type: 'TXT',
    sizeLabel: '19 KB',
    status: 'Demo precargado',
    isDemo: true,
    uploadedAt: '16:31:44',
  },
]

export const MOCK_CASES = [
  {
    id: 'case-demo-001',
    isDemo: true,
    title: 'Caso Demo 1 (Válido): Ruta cultural y gastronómica en Bogotá',
    shortLabel: 'Demo 1 · Válido (Bogotá)',
    createdAt: 'Escenario de demostración',
    coverImage:
      'https://images.unsplash.com/photo-1568632234157-ce7aecd03d0d?auto=format&fit=crop&w=1200&q=80',
    regionTag: 'Bogotá · Centro Histórico y Monserrate',
    formSnapshot: {
      description:
        'Quiero hacer un recorrido cultural y gastronómico de medio día por el centro histórico de Bogotá, visitando algún museo emblemático, tomando café especial y cerrando en un mirador al atardecer.',
      currentLocation: 'Centro Internacional, Bogotá',
      budget: '$180.000 COP',
      availableTime: '6 horas',
      interests: 'Historia, Café, Miradores, Gastronomía',
      imagePreview: null,
      imageName: '',
    },
    validationStatus: 'valido',
    validationSummary:
      'Tu solicitud tiene toda la información necesaria: punto de inicio claro, tiempo suficiente (6 horas) y presupuesto acorde a las actividades.',
    clarificationQuestions: [],
    structuredJson: {
      case_id: 'case-demo-001',
      mode: 'demo_simulation',
      domain: 'turismo_experiencias',
      validation: {
        status: 'valido',
        confidence: 0.96,
        missing_fields: [],
        contradictions: [],
      },
      traveler_profile: {
        origin: 'Centro Internacional, Bogotá (4.6156, -74.0682)',
        budget_cop: 180000,
        available_hours: 6,
        interests: ['historia', 'cafe', 'miradores', 'gastronomia'],
        modality: 'caminata + taxi corto',
      },
      rag_context_used: [
        'guia_patrimonio_bogota_2026.pdf',
        'tarifas_museos_y_teleferico.csv',
        'recomendaciones_gastronomicas_centro.txt',
      ],
      itinerary_summary: {
        stops_count: 4,
        total_distance_km: 5.8,
        estimated_duration: '5 h 30 min',
        estimated_cost_cop: 142000,
      },
    },
    itinerary: {
      title: 'Tarde histórica, café colombiano y atardecer en Monserrate',
      editorialSubtitle:
        'Un recorrido cómodo de 5 horas y media combinando tramos cortos a pie y un traslado breve hacia el teleférico.',
      originPoint: {
        name: 'Centro Internacional, Bogotá',
        lat: 4.6156,
        lng: -74.0682,
      },
      totalDistance: '5.8 km en total',
      totalDuration: '5 h 30 min',
      estimatedBudget: '$142.000 COP',
      userBudgetRef: '$180.000 COP',
      budgetBreakdown: [
        { concept: 'Entrada al Museo del Oro', amount: '$5.000 COP' },
        { concept: 'Degustación de café en La Candelaria', amount: '$24.000 COP' },
        { concept: 'Entrada al Museo Botero', amount: '$0 COP (Gratis)' },
        { concept: 'Teleférico ida/regreso + cena típica en Monserrate', amount: '$101.000 COP' },
        { concept: 'Traslados urbanos estimados (taxis cortos)', amount: '$12.000 COP' },
      ],
      confirmed: false,
      confirmedAt: null,
      confirmationCode: null,
      stops: [
        {
          order: 1,
          name: 'Museo del Oro',
          category: 'Museo e historia',
          timeSlot: '13:00 – 14:30',
          lat: 4.6018,
          lng: -74.0721,
          distanceFromPrev: '1.6 km desde tu punto de inicio',
          transportMode: 'Taxi (12 min) o caminando (22 min)',
          estimatedCost: '$5.000 COP',
          image:
            'https://images.unsplash.com/photo-1590073844006-33379778ae09?auto=format&fit=crop&w=900&q=80',
          description:
            'Visita las salas principales de piezas prehispánicas y la famosa Balsa Muisca. Está ubicado sobre el corredor peatonal del centro.',
          sources: [
            'guia_patrimonio_bogota_2026.pdf (pág. 8)',
            'tarifas_museos_y_teleferico.csv (fila 4)',
          ],
        },
        {
          order: 2,
          name: 'Café de especialidad en La Candelaria',
          category: 'Café local',
          timeSlot: '14:45 – 15:35',
          lat: 4.5981,
          lng: -74.0698,
          distanceFromPrev: '800 m desde el Museo del Oro',
          transportMode: 'Caminando (11 min)',
          estimatedCost: '$24.000 COP',
          image:
            'https://images.unsplash.com/photo-1495474472287-4d71bcdd2085?auto=format&fit=crop&w=900&q=80',
          description:
            'Pausa tranquila para probar cafés cultivados en Huila y Cundinamarca entre calles coloniales y murales.',
          sources: ['recomendaciones_gastronomicas_centro.txt (sección 2)'],
        },
        {
          order: 3,
          name: 'Plaza de Bolívar y Museo Botero',
          category: 'Arte y arquitectura',
          timeSlot: '15:45 – 16:45',
          lat: 4.5968,
          lng: -74.0735,
          distanceFromPrev: '600 m por calle peatonal',
          transportMode: 'Caminando (9 min)',
          estimatedCost: 'Entrada gratuita',
          image:
            'https://images.unsplash.com/photo-1518998053901-5348d3961a04?auto=format&fit=crop&w=900&q=80',
          description:
            'Recorrido por una de las colecciones de arte más queridas del país en una casona colonial con patios jardines.',
          sources: [
            'guia_patrimonio_bogota_2026.pdf (pág. 14)',
            'tarifas_museos_y_teleferico.csv (fila 9)',
          ],
        },
        {
          order: 4,
          name: 'Cerro de Monserrate al atardecer',
          category: 'Mirador y cena',
          timeSlot: '17:05 – 18:30',
          lat: 4.6057,
          lng: -74.0555,
          distanceFromPrev: '2.8 km hasta la base del cerro',
          transportMode: 'Taxi (10 min) + Teleférico (5 min)',
          estimatedCost: '$101.000 COP (teleférico + cena)',
          image:
            'https://images.unsplash.com/photo-1534351590666-13e3e96b5017?auto=format&fit=crop&w=900&q=80',
          description:
            'Subida en teleférico para ver iluminarse toda la ciudad al caer el sol y cerrar con ajiaco santafereño o chocolate caliente.',
          sources: [
            'tarifas_museos_y_teleferico.csv (fila 15)',
            'recomendaciones_gastronomicas_centro.txt (sección 5)',
          ],
        },
      ],
      citedSources: [
        'guia_patrimonio_bogota_2026.pdf',
        'tarifas_museos_y_teleferico.csv',
        'recomendaciones_gastronomicas_centro.txt',
      ],
    },
    chatHistory: [
      {
        id: 'msg-1',
        role: 'user',
        content: '¿El Museo del Oro abre todos los días?',
        timestamp: '16:36',
      },
      {
        id: 'msg-2',
        role: 'assistant',
        content:
          'Según la guía de tarifas cargada, el Museo del Oro cierra los lunes. De martes a sábado abre de 9:00 a. m. a 7:00 p. m., y los domingos de 10:00 a. m. a 5:00 p. m. con entrada gratuita.',
        timestamp: '16:36',
      },
    ],
    traceabilityLogs: [
      {
        id: 'trace-1',
        agent: 'Agente Orquestador',
        tool: 'intake_router (demo)',
        source: 'Formulario de viaje',
        status: 'ok',
        timestamp: '16:35:02',
        detail: 'Recepción de parámetros y clasificación en dominio turístico.',
      },
      {
        id: 'trace-2',
        agent: 'Agente Validador',
        tool: 'gemini_schema_validator (demo)',
        source: 'GEMINI_MODEL (gemini-2.5-flash)',
        status: 'ok',
        timestamp: '16:35:04',
        detail: 'Estado determinado: valido (confianza 0.96). Sin contradicciones.',
      },
      {
        id: 'trace-3',
        agent: 'Agente RAG Documental',
        tool: 'rag_retrieve_chunks (demo)',
        source: 'guia_patrimonio_bogota_2026.pdf, tarifas_museos_y_teleferico.csv',
        status: 'ok',
        timestamp: '16:35:06',
        detail: 'Recuperados 6 fragmentos con horarios, tarifas y recomendaciones.',
      },
      {
        id: 'trace-4',
        agent: 'Agente Geoespacial',
        tool: 'nominatim_geocode + ors_route_matrix (demo)',
        source: 'Nominatim OSM / OpenRouteService',
        status: 'ok',
        timestamp: '16:35:08',
        detail: 'Geocodificados 5 puntos y calculada ruta óptima de 5.8 km.',
      },
      {
        id: 'trace-5',
        agent: 'Agente Planificador',
        tool: 'build_itinerary_proposal (demo)',
        source: 'Contexto RAG + Matriz de distancias',
        status: 'pending_confirmation',
        timestamp: '16:35:10',
        detail:
          'Propuesta lista; esperando confirmación explícita del usuario antes de guardar.',
      },
    ],
  },
  {
    id: 'case-demo-002',
    isDemo: true,
    title: 'Caso Demo 2 (Insuficiente): Faltan datos de origen y tiempo',
    shortLabel: 'Demo 2 · Insuficiente',
    createdAt: 'Escenario de demostración',
    coverImage:
      'https://images.unsplash.com/photo-1469854523086-cc02fe5d8800?auto=format&fit=crop&w=1200&q=80',
    regionTag: 'Pendiente de completar datos',
    formSnapshot: {
      description: 'Quiero salir a pasear y conocer lugares bonitos pronto.',
      currentLocation: '',
      budget: '',
      availableTime: '',
      interests: 'Pasear',
      imagePreview: null,
      imageName: '',
    },
    validationStatus: 'insuficiente',
    validationSummary:
      'Nos encantaría armar tu ruta, pero aún nos falta saber desde dónde sales, cuánto tiempo tienes y tu presupuesto aproximado.',
    clarificationQuestions: [
      '¿Desde qué ciudad, barrio o punto de referencia comienzas tu recorrido?',
      '¿Cuánto tiempo libre tienes (por ejemplo: 4 horas, todo el día o fin de semana)?',
      '¿Con qué presupuesto aproximado cuentas por persona?',
      '¿Qué tipo de plan prefieres: naturaleza, museos, gastronomía o miradores?',
    ],
    structuredJson: {
      case_id: 'case-demo-002',
      mode: 'demo_simulation',
      domain: 'turismo_experiencias',
      validation: {
        status: 'insuficiente',
        confidence: 0.94,
        missing_fields: ['current_location', 'available_time', 'budget'],
        contradictions: [],
      },
      clarification_required: true,
    },
    itinerary: null,
    chatHistory: [
      {
        id: 'msg-ins-1',
        role: 'assistant',
        content:
          'Para recomendarte lugares cercanos y que te alcance el tiempo, cuéntame desde dónde sales, cuántas horas tienes y tu presupuesto aproximado.',
        timestamp: '16:20',
      },
    ],
    traceabilityLogs: [
      {
        id: 'trace-ins-1',
        agent: 'Agente Orquestador',
        tool: 'intake_router (demo)',
        source: 'Formulario de viaje',
        status: 'ok',
        timestamp: '16:20:11',
        detail: 'Solicitud recibida sin ubicación ni tiempo disponible.',
      },
      {
        id: 'trace-ins-2',
        agent: 'Agente Validador',
        tool: 'gemini_schema_validator (demo)',
        source: 'GEMINI_MODEL (gemini-2.5-flash)',
        status: 'warning',
        timestamp: '16:20:13',
        detail: 'Estado: insuficiente (faltan ubicación, tiempo y presupuesto).',
      },
    ],
  },
  {
    id: 'case-demo-003',
    isDemo: true,
    title: 'Caso Demo 3 (Contradictorio): Tiempo y presupuesto no compatibles',
    shortLabel: 'Demo 3 · Contradictorio',
    createdAt: 'Escenario de demostración',
    coverImage:
      'https://images.unsplash.com/photo-1506744038136-46273834b3fb?auto=format&fit=crop&w=1200&q=80',
    regionTag: 'Sur de Bogotá ↔ Zipaquirá (~62 km)',
    formSnapshot: {
      description:
        'Quiero ir caminando desde el sur de Bogotá hasta la Catedral de Sal de Zipaquirá, entrar al recorrido, almorzar menú especial y volver en 45 minutos con $8.000 COP.',
      currentLocation: 'Portal Tunal, Bogotá',
      budget: '$8.000 COP',
      availableTime: '45 minutos',
      interests: 'Historia, Gastronomía',
      imagePreview: null,
      imageName: '',
    },
    validationStatus: 'contradictorio',
    validationSummary:
      'La distancia hasta Zipaquirá (más de 60 km por trayecto) y el valor de las entradas no alcanzan con 45 minutos ni con $8.000 COP.',
    clarificationQuestions: [
      'Ir y volver a Zipaquirá toma entre 6 y 8 horas en transporte. ¿Tienes más tiempo disponible o prefieres visitar un lugar a menos de 45 minutos de tu ubicación?',
      'La entrada a la Catedral de Sal y el almuerzo superan los $8.000 COP. ¿Deseas ampliar tu presupuesto o buscar planes gratuitos cerca de ti?',
    ],
    structuredJson: {
      case_id: 'case-demo-003',
      mode: 'demo_simulation',
      domain: 'turismo_experiencias',
      validation: {
        status: 'contradictorio',
        confidence: 0.98,
        missing_fields: [],
        contradictions: [
          'Distancia (~62 km por sentido) incompatible con caminata y ventana de 45 minutos.',
          'Presupuesto ($8.000 COP) menor a la tarifa de ingreso y alimentación solicitada.',
        ],
      },
      clarification_required: true,
    },
    itinerary: null,
    chatHistory: [
      {
        id: 'msg-con-1',
        role: 'assistant',
        content:
          'Con 45 minutos y $8.000 COP no alcanzarías a llegar a Zipaquirá, pero sí podemos armar un paseo cercano por el Parque El Tunal o el mirador de Paraíso en TransMiCable. ¿Te gustaría esa opción?',
        timestamp: '16:10',
      },
    ],
    traceabilityLogs: [
      {
        id: 'trace-con-1',
        agent: 'Agente Validador',
        tool: 'consistency_checker (demo)',
        source: 'GEMINI_MODEL + tarifas_museos_y_teleferico.csv',
        status: 'warning',
        timestamp: '16:10:29',
        detail: 'Detectado conflicto entre distancia, tiempo y presupuesto.',
      },
    ],
  },
  {
    id: 'case-demo-004',
    isDemo: true,
    title: 'Caso Demo 4 (Ajeno): Tema no relacionado con viajes',
    shortLabel: 'Demo 4 · Tema ajeno',
    createdAt: 'Escenario de demostración',
    coverImage:
      'https://images.unsplash.com/photo-1488646953014-85cb44e25828?auto=format&fit=crop&w=1200&q=80',
    regionTag: 'Consulta fuera del tema de viajes',
    formSnapshot: {
      description:
        'Necesito configurar un servidor con Kubernetes, Nginx y arreglar unas tablas SQL de contabilidad.',
      currentLocation: 'N/A',
      budget: 'N/A',
      availableTime: 'N/A',
      interests: 'Servidores, Contabilidad',
      imagePreview: null,
      imageName: '',
    },
    validationStatus: 'ajeno',
    validationSummary:
      'Esta herramienta está pensada únicamente para planear viajes, paseos y experiencias turísticas.',
    clarificationQuestions: [
      'Cuéntanos qué ciudad, pueblo, museo, parque natural o ruta gastronómica te gustaría visitar para ayudarte a armar tu viaje.',
    ],
    structuredJson: {
      case_id: 'case-demo-004',
      mode: 'demo_simulation',
      domain: 'fuera_de_dominio',
      validation: {
        status: 'ajeno',
        confidence: 0.99,
        detected_topic: 'infraestructura_ti_y_contabilidad',
      },
      clarification_required: true,
    },
    itinerary: null,
    chatHistory: [
      {
        id: 'msg-aje-1',
        role: 'assistant',
        content:
          'Solo puedo ayudarte con planes turísticos, rutas y destinos. Cuando quieras organizar un paseo o viaje, escríbeme a dónde te gustaría ir.',
        timestamp: '15:55',
      },
    ],
    traceabilityLogs: [
      {
        id: 'trace-aje-1',
        agent: 'Agente Validador',
        tool: 'domain_guardrail (demo)',
        source: 'GEMINI_MODEL (gemini-2.5-flash)',
        status: 'rejected',
        timestamp: '15:55:04',
        detail: 'Solicitud rechazada amablemente por no pertenecer a turismo.',
      },
    ],
  },
]
