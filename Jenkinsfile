pipeline {
    agent any

    options {
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
        timeout(time: 10, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '20'))
    }

    triggers {
        githubPush()
    }

    stages {
        stage('Checkout') {
            steps {
                deleteDir()
                checkout scm
            }
        }

        stage('Python environment') {
            steps {
                script {
                    if (isUnix()) {
                        sh 'python3 -m venv .venv'
                    } else {
                        bat 'python -m venv .venv'
                    }
                }
            }
        }

        stage('Install dependencies') {
            steps {
                script {
                    if (isUnix()) {
                        sh '.venv/bin/python -m pip install --disable-pip-version-check -r requirements-ci.txt'
                    } else {
                        bat '.venv\\Scripts\\python.exe -m pip install --disable-pip-version-check -r requirements-ci.txt'
                    }
                }
            }
        }

        stage('Unit tests') {
            steps {
                script {
                    if (isUnix()) {
                        sh '.venv/bin/python -m xmlrunner discover -s tests -o reports -v'
                    } else {
                        bat '.venv\\Scripts\\python.exe -m xmlrunner discover -s tests -o reports -v'
                    }
                }
            }
            post {
                always {
                    junit testResults: 'reports/TEST-*.xml', allowEmptyResults: false, skipPublishingChecks: true
                }
            }
        }
    }
}
