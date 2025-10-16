// Runtime configuration
window.APP_CONFIG = {
    // Add your production backend URL here
    BACKEND_URL: 'https://plottwist-backend.onrender.com',

    // Optional: Different URLs for different environments
    // Uncomment if needed
    // DEVELOPMENT: {
    //   BACKEND_URL: 'http://localhost:8000'
    // },

    I18N: {
        Default_LANGUAGE: 'en',
        //Supported languages
        SUPPORTED_LANGUAGES: {
            'en': 'English',
            'zh': '简体中文',
            'ja': '日本語',
            'fr': 'Français',
            'de': 'Deutsch'
        },
        //Language Resource Loading config
        RESOURCE_LOADING: {
            BASE_PATH: '/locales',
            //File name pattern
            FILE_PATTERN: '{lang}.json',
            // Enable async loading
            ASYNC_LOAD: true,

            // Cache duration in minutes
            CACHE_TTL: 60
        },

        // Fallback strategies
        FALLBACK_STRATEGY: {
            // Primary fallback language
            PRIMARY_FALLBACK: 'en',

            // Enable gradual fallback (en-US -> en)
            GRADUAL_FALLBACK: true,

            // Allow missing translations in console
            ALLOW_MISSING_TRANSLATIONS: false
        },
        //Localization formats
        Formats: {
            DATE: {
                'en': 'MM/dd/yyyy',
                'zh': 'yyyy年MM月dd日',
                'ja': 'yyyy/MM/dd',
                'fr': 'dd/MM/yyyy',
                'de': 'dd.MM.yyyy'
            },
            TIME: {
                'en': 'hh:mm a',
                'zh': 'HH:mm',
                'ja': 'HH:mm',
                'fr': 'HH:mm',
                'de': 'HH:mm'
            }
        },
        //Text direction
        TEXT_DIRECTION: {
            'en': 'ltr',
            'zh': 'ltr',
            'ja': 'ltr',
            'ar': 'rtl'
        }
    },
    //Enviroment-specific overrides
    ENVIRONMENTS: {
        DEVELOPMENT: {
            BACKEND_URL: 'http://localhost:8000',
            I18N: {
                RESOURCE_LOADING: {
                    BASE_PATH: 'http://localhost:3000/locales/',
                    CACHE_TTL: 0 // Disable cache in development
                }
            }
        },
        PRODUCTION: {
            I18N: {
                RESOURCE_LOADING: {
                    BASE_PATH: 'https://cdn.example.com/locales/'
                }
            }
        }
    },
    //Application Medata
    VERSION: '1.0.0'
};
//log config
console.log('Localized app configuration loaded:',{
    ...window.APP_CONFIG,
    I18N:{
        ...window.APP_CONFIG.I18N,
        RESOURCE_LOADING:{
            ...window.APP_CONFIG.I18N.RESOURCE_LOADING,
            BASE_PATH: '***/locales/'
        }
    }
});
  
  // Log configuration on startup
  console.log('App configuration loaded:', window.APP_CONFIG);